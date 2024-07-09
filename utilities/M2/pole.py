import atexit
from pathlib import Path
import threading
import time

from PY_Motion.main import PMDAxisInterface, PMDCommunicationError
from PY_Motion.commands import PMDCommandError
from PY_Motion.pmd_types import *
from motor import MOTOR_CYCLE_TIME_USECS, Motor

# constants, universal
USECS_PER_SEC = 1000000

# constants, determined by hardware
POLE_LENGTH_MM = 9.0
POLE_STEPS_PER_MM = 251.9526
POLE_ENCODER_RATIO_COUNTS = 10    
POLE_ENCODER_RATIO_STEPS = 1

# constants, user configurable
POLE_MOTOR_MICROSTEPPING = 256
POLE_VELOCITY_STEPS_PER_SEC = 128.0
POLE_ACCELERATION_STEPS_PER_SEC_SQUARED = 8.0
POLE_MOTOR_STOP_TIME_SECS = 0.1     # time to wait after moving before setting hold current
POLE_MOTOR_SETTLE_TIME_SECS = 0.25  # time to wait after setting hold current before reading position
M2_HOMED_STATE_DIRECTORY = '.'
M2_HOMED_STATE_FILE = M2_HOMED_STATE_DIRECTORY + '/homed'

# constants, calculated
POLE_LENGTH_STEPS = round(POLE_LENGTH_MM * POLE_STEPS_PER_MM)
POLE_VELOCITY_RAW_VALUE = \
    round(POLE_VELOCITY_STEPS_PER_SEC * MOTOR_CYCLE_TIME_USECS * POLE_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
POLE_ACCELERATION_RAW_VALUE = \
    round(POLE_ACCELERATION_STEPS_PER_SEC_SQUARED * MOTOR_CYCLE_TIME_USECS * POLE_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)


class MotionError(Exception):
    """Indicates the pole axis failed to move as commanded"""
    pass


class MotionStopped(Exception):
    """Indicates a commanded pole move was stopped by user request"""
    pass


class Pole:
    """Represents an M2 focus/tilt stage pole
    """
    _threading_lock = threading.Lock()
    _threading_barrier = threading.Barrier(3)

    def __init__(
            self, pmd: PMDAxisInterface, axis: PMDAxis,
            motor_drive_current: float, motor_hold_current: float, mechanical_zero_offset: int
        ):
        self._pmd = pmd
        self._mechanical_zero_offset = mechanical_zero_offset
        self._positive_limit = self._negative_limit = 0
        self._motion_thread = threading.Thread(target=self._execute_move_on_event, daemon=True)
        self._motion_thread.name = f'Pole axis {axis.value} motion (0x{id(self._motion_thread):08X})'
        self._motion_thread_running = False
        self._exit_motion_thread = False
        self._motion_event = threading.Event()
        self._move = None
        self._stop_motion = False
        with pmd.lock:
            pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
            pmd.SetSignalSense(axis, PMDSignalSense(0x183d))
            pmd.SetEncoderSource(axis, PMDEncoderSource.INCREMENTAL)
            pmd.SetEncoderToStepRatio(axis, POLE_ENCODER_RATIO_COUNTS, POLE_ENCODER_RATIO_STEPS * POLE_MOTOR_MICROSTEPPING)
            pmd.SetActualPositionUnits(axis, PMDPositionUnits.STEPS)
            pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.ABRUPT_STOP)
            pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.ABRUPT_STOP)
            self._motor = Motor(pmd, axis, motor_drive_current, motor_hold_current, POLE_MOTOR_MICROSTEPPING)
            self._motor.enable_encoder()
        atexit.register(self._shutdown_Pole)
        self._motion_thread.start()


    def _shutdown_Pole(self) -> None:
        """ Releases all system resources used by the Pole object and cuts power to motors
        """
        self._exit_motion_thread = True
        self._stop_motion = True
        self._motion_event.set()
        self._motion_thread.join(1)
        print(f'Thread {self._motion_thread.name} complete')
        with self._pmd.lock:
            self._motor.power_down()
            self._motor.disable_encoder()

    def _wait_for_motion_complete(self) -> None:
        """Polls motion controller until commanded move is complete, applies
            hold current and waits for motor to settle

        :raises MotionStopped: if motion was stopped by user request
        """
        pmd = self._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        with pmd_lock:
            status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            time.sleep(0.1)
            with pmd_lock:
                status = pmd.GetActivityStatus(axis)
        time.sleep(POLE_MOTOR_STOP_TIME_SECS)
        with pmd_lock:
            motor.hold_position()
        time.sleep(POLE_MOTOR_SETTLE_TIME_SECS)
        if self._stop_motion:
            raise MotionStopped('stop command received -- motion terminated')

    def _home(self) -> None:
        """Moves pole to the home position

        :raises MotionError: if pole fails to move to the home position
        """
        cls = self.__class__
        pmd = self._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        print(f'Homing pole axis {axis.value}')
        # move to the positive limit
        with pmd_lock:
            at_positive_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.POSITIVE_LIMIT
            if not at_positive_limit:
                    print(f'Moving pole axis {axis.value} to positive limit')
                    pmd.SetAcceleration(axis, POLE_ACCELERATION_RAW_VALUE)
                    pmd.SetVelocity(axis, POLE_VELOCITY_RAW_VALUE)
                    pmd.SetActualPosition(axis, 0)
                    pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                    motor.move_to_position(POLE_LENGTH_STEPS)
        if not at_positive_limit:
            self._wait_for_motion_complete()
        with pmd_lock:
            at_positive_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.POSITIVE_LIMIT
        if not at_positive_limit:
            cls._threading_barrier.abort()
            Path(M2_HOMED_STATE_FILE).unlink(missing_ok=True)
            raise MotionError(f'Pole axis {axis.value} failed to detect positive limit')
        self._positive_limit = 0
        cls._threading_barrier.wait()
        # move to the negative limit
        with pmd_lock:
            at_negative_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.NEGATIVE_LIMIT
            if not at_negative_limit:
                    print(f'Moving pole axis {axis.value} to negative limit')
                    pmd.SetAcceleration(axis, POLE_ACCELERATION_RAW_VALUE)
                    pmd.SetVelocity(axis, POLE_VELOCITY_RAW_VALUE)
                    pmd.SetActualPosition(axis, 0)
                    pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                    motor.move_to_position(-POLE_LENGTH_STEPS)
        if not at_negative_limit:
            self._wait_for_motion_complete()
        with pmd_lock:
            at_negative_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.NEGATIVE_LIMIT
        if not at_negative_limit:
            cls._threading_barrier.abort()
            Path(M2_HOMED_STATE_FILE).unlink(missing_ok=True)
            raise MotionError(f'Pole axis {axis.value} failed to detect negative limit')
        with pmd_lock:
            self._positive_limit = -motor.get_position()
        cls._threading_barrier.wait()
        # move towards the positive limit and coast to a stop when the index is detected
        print(f'Seeking encoder index on pole axis {axis.value}')
        bitmask = PMDSignalStatus.ENCODER_INDEX.value
        value = (bitmask << 16)
        breakpt = PMDBreakpoint.BREAKPOINT1
        with pmd_lock:
            pmd.SetBreakpointValue(axis, breakpt, value)
            pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
            pmd.SetAcceleration(axis, POLE_ACCELERATION_RAW_VALUE >> 1)
            pmd.SetVelocity(axis, POLE_VELOCITY_RAW_VALUE)
            pmd.SetActualPosition(axis, 0)
            pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
            motor.move_to_position(POLE_LENGTH_STEPS)
        self._wait_for_motion_complete()
        with pmd_lock:
            status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            cls._threading_barrier.abort()
            Path(M2_HOMED_STATE_FILE).unlink(missing_ok=True)
            raise MotionError(f'Pole axis {axis.value} failed to detect encoder index moving to positive limit')
        cls._threading_barrier.wait()
        # move towards the negative limit at 1/4 speed and coast to a stop when the index is detected
        with pmd_lock:
            pmd.SetBreakpointValue(axis, breakpt, value)
            pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
            pmd.SetAcceleration(axis, POLE_ACCELERATION_RAW_VALUE >> 3)
            pmd.SetVelocity(axis, POLE_VELOCITY_RAW_VALUE >> 2)
            pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
            motor.move_to_position(-POLE_LENGTH_STEPS)
        self._wait_for_motion_complete()
        with pmd_lock:
            status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            cls._threading_barrier.abort()
            Path(M2_HOMED_STATE_FILE).unlink(missing_ok=True)
            raise MotionError(f'Pole axis {axis.value} failed to detect encoder index moving to negative limit')
        cls._threading_barrier.wait()
        # move towards the postive limit again at 1/16 speed and immediately stop when the index is detected
        with pmd_lock:
            pmd.SetBreakpointValue(axis, breakpt, value)
            pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.ABRUPT_STOP, PMDTrigger.SIGNAL_STATUS)
            pmd.SetAcceleration(axis, POLE_ACCELERATION_RAW_VALUE >> 5)
            pmd.SetVelocity(axis, POLE_VELOCITY_RAW_VALUE >> 4)
            pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
            motor.move_to_position(POLE_LENGTH_STEPS)
        self._wait_for_motion_complete()
        with pmd_lock:
            status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            cls._threading_barrier.abort()
            Path(M2_HOMED_STATE_FILE).unlink(missing_ok=True)
            raise MotionError(f'Pole axis {axis.value} failed to detect encoder index moving back to positive limit')
        cls._threading_barrier.wait()
        # zero position
        with pmd_lock:
            index_offset = motor.get_position()
            pmd.SetActualPosition(axis, 0)
        self._negative_limit = -index_offset
        self._positive_limit -= index_offset
        # move to mechanical zero offset, if any
        if self._mechanical_zero_offset != 0:
            print(f'Moving pole axis {axis.value} to mechanical zero offset {self._mechanical_zero_offset / POLE_STEPS_PER_MM:.3f} ({self._mechanical_zero_offset})')
            with pmd_lock:
                pmd.SetAcceleration(axis, POLE_ACCELERATION_RAW_VALUE >> 1)
                pmd.SetVelocity(axis, POLE_VELOCITY_RAW_VALUE >> 1)
                pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                motor.move_to_position(self._mechanical_zero_offset)
            self._wait_for_motion_complete()
            with pmd_lock:
                index_offset = motor.get_position()
                pmd.SetActualPosition(axis, 0)
            self._negative_limit -= index_offset
            self._positive_limit -= index_offset
        print(f'Pole axis {axis.value} homing complete')

    def _change_position(self, position: int) -> None:
        """Move pole to the specified position

        :param position: pole position to move to as offset from zero in steps
        """
        pmd = self._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        print(f'Changing pole axis {axis.value} position to {position / POLE_STEPS_PER_MM:.3f} ({position})')
        with pmd_lock:
            start_position = motor.get_position()
        if start_position == position:
            return
        with pmd_lock:
            pmd.SetAcceleration(axis, POLE_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, POLE_VELOCITY_RAW_VALUE)
            pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
            motor.move_to_position(position)
        self._wait_for_motion_complete()
        position = motor.get_position()
        print(f'Pole axis {axis.value} position is now {position / POLE_STEPS_PER_MM:.3f} ({position})')

    def _execute_move_on_event(self) -> None:
        """Method invoked by the run method of the motion thread of pole axis
        """
        print(f'Thread {self._motion_thread.name} starting')
        while not self._exit_motion_thread:
            self._motion_event.wait()
            self._motion_event.clear()
            if self._exit_motion_thread:
                break
            print(f'Thread {self._motion_thread.name} running')
            try:
                if isinstance(self._move, tuple):
                    self._move[0](self._move[1])
                else:
                    self._move()
            except PMDCommunicationError as ex:
                print(f'{ex.__class__.__name__}: {ex}')
            except PMDCommandError as ex:
                print(f'{ex.__class__.__name__}: {ex.command} - {ex.message}')
            except MotionError as ex:
                print(f'{ex.__class__.__name__}: {ex}')
            except MotionStopped as ex:
                print(f'{ex.__class__.__name__}: {ex}')
            except threading.BrokenBarrierError as ex:
                pass
            with self.__class__._threading_lock:
                self._motion_thread_running = False
                self._stop_motion = False

    @property
    def axis(self) -> PMDAxis:
        """Returns pole motor axis

        :return: pole motor axis
        """
        return self._motor.axis

    @property
    def mechanical_zero_offset(self) -> int:
        """Returns pole motor mechanical_zero_offset

        :return: pole motor mechanical_zero_offset
        """
        return self._mechanical_zero_offset

    @mechanical_zero_offset.setter
    def mechanical_zero_offset(self, value: int) -> None:
        """Sets pole motor mechanical_zero_offset
        """
        self._mechanical_zero_offset = value

    @property
    def position(self) -> int:
        """Returns current pole position

        :return: offset of focus stage from home position in steps
        """
        with self._pmd.lock:
            return self._motor.get_position()

    @property
    def positive_limit(self) -> int:
        return self._positive_limit

    @property
    def at_positive_limit(self) -> bool:
        """Returns True if at positive limit, otherwise False

        :return: True if at positive limit, otherwise False
        """
        pmd = self._pmd
        with pmd.lock:
            return not pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.POSITIVE_LIMIT

    @property
    def negative_limit(self) -> int:
        return self._negative_limit

    @property
    def at_negative_limit(self) -> bool:
        """Returns True if at negative limit, otherwise False

        :return: True if at negative limit, otherwise False
        """
        pmd = self._pmd
        with pmd.lock:
            return not pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.NEGATIVE_LIMIT

    @property
    def is_moving(self) -> bool:
        """Returns true if pole position is currently changing

        :return: true if pole position is currently changing
        """
        return self._motion_thread_running

    def home(self) -> bool:
        """Causes pole to start moving to its home position

        :return: False if focus stage is already busy moving, otherwise True
        """
        cls = self.__class__
        if self._motion_thread_running:
            return False
        with cls._threading_lock:
            if self._motion_thread_running:
                return False
            self._motion_thread_running = True
            self._move = self._home
            if cls._threading_barrier.broken:
               cls._threading_barrier.reset()
        self._motion_event.set()
        return True

    def stop(self) -> None:
        """Causes a moving pole to immediately stop moving
        """
        cls = self.__class__
        if not self._motion_thread_running:
            return
        with cls._threading_lock:
            if not self._motion_thread_running:
                return
            self._stop_motion = True
        pmd = self._pmd
        axis = self._motor.axis
        with pmd.lock:
            pmd.SetStopMode(axis, PMDStopMode.ABRUPT_STOP)
            pmd.Update(axis)

    def change_position(self, position: int) -> bool:
        """Causes pole to start moving to the specified position

        :param position: step position to move to
        :return: False if pole is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        cls = self.__class__
        pmd = self._pmd
        motor = self._motor
        axis = motor.axis
        with pmd.lock:
            current_position = motor.get_position()
            signal_status = pmd.GetSignalStatus(axis)
        if (not signal_status & PMDSignalStatus.NEGATIVE_LIMIT) and position < current_position:
            print(f'attempt to move pole axis {axis.value} into negative limit')
            return False
        if (not signal_status & PMDSignalStatus.POSITIVE_LIMIT) and position > current_position:
            print(f'attempt to move pole axis {axis.value} into positive limit')
            return False
        if self._motion_thread_running:
            print(f'pole axis {axis.value} is currently in motion')
            return False
        with cls._threading_lock:
            if self._motion_thread_running:
                print(f'pole axis {axis.value} is currently in motion')
                return False
            self._motion_thread_running = True
            self._move = (self._change_position, position)
        self._motion_event.set()
        return True

