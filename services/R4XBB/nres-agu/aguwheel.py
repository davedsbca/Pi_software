import atexit
import json
import logging
import threading
import time
import typing

from fpga import FPGAInterface
from motor import MOTOR_CYCLE_TIME_USECS, Motor
from PY_Motion.main import PMDAxisInterface, PMDCommunicationError
from PY_Motion.commands import PMDCommandError
from PY_Motion.pmd_types import *

# constants, universal
USECS_PER_SEC = 1000000
CRC8_POLYNOMIAL = 0x131  # P(x) = x^8 + x^5 + x^4 + 1 = 100110001

# constants, determined by hardware
AW_MOTOR_STEPS_PER_REV = 400
AW_PULLEY_RATIO = 59.0 / 9.309
AW_WHEEL_POSITIONS = 5
AW_MIN_STEPS_PER_POS = 30
AW_POSITION_VALUES = {0b0001: 4, 0b0010: 3, 0b1000: 1, 0b1001: 2, 0b1111: 0}
#AW_POSITION_VALUES = {0b0001: 0, 0b0010: -1, 0b0011: 1, 0b0100: -1, 0b0101: 2, 0b0110: -1, 0b0111: 3, 0b1000: -1, 0b1001: 4, 0b1111: -1} ### OXFOCUS HACK

# constants, user configurable
AW_CONFIG_FILE = '/lco/etc/aguwheel.conf'
AW_MOTOR_DRIVE_CURRENT_AMPS = 0.6
AW_MOTOR_HOLD_CURRENT_AMPS = 0.0
AW_MOTOR_MICROSTEPPING = 64
AW_VELOCITY_STEPS_PER_SEC = 150.0
AW_ACCELERATION_STEPS_PER_SEC_SQUARED = 15.0
AW_MOTOR_STOP_TIME_SECS = 0.2     # time to wait after moving before setting hold current
AW_MOTOR_SETTLE_TIME_SECS = 0.5   # time to wait after setting hold current before reading position
AW_STEPS_INTO_DETECTED_DETENT = 4 # extra steps to take into detent when centering in one

# constants, calculated
AW_STEPS_PER_REV = AW_MOTOR_STEPS_PER_REV * AW_PULLEY_RATIO
AW_VELOCITY_RAW_VALUE = \
    round(AW_VELOCITY_STEPS_PER_SEC * MOTOR_CYCLE_TIME_USECS * AW_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
AW_ACCELERATION_RAW_VALUE = \
    round(AW_ACCELERATION_STEPS_PER_SEC_SQUARED * MOTOR_CYCLE_TIME_USECS * AW_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)

# filterwheel SPI commands
SPI_COMMAND_READ_AW_POSITION = bytes(b'\x62\x00\x00')

log = logging.getLogger()


class SensorError(Exception):
    """Indicates an illegal sensor value was detected"""
    pass


class MotionError(Exception):
    """Indicates the filterwheel failed to move as commanded"""
    pass


class MotionStopped(Exception):
    """Indicates a commanded filterwheel move was stopped by user request"""
    pass


class AGUWheel:
    """Represents a 5 position AGU wheel

    Note: an AGUWheel object cannot be instantiated directly.  Use the
    :func:`~aguwheel.AGUWheel.get_wheel` factory method to get
    the appropriate AGUWheel object
    """
    __instantiation_key = object()
    _pmd = None
    _fpga = None
    _threading_lock = None
    _wheel = None

    def __init__(self, key: object, motor_drive_current: float, ignore_detent_sensor: bool):
        if key != AGUWheel.__instantiation_key:
            raise TypeError('Filterwheel instantiation prohibited; use factory method get_filterwheels')
        self.wheel_positions = AW_WHEEL_POSITIONS
        self._steps_per_position = AW_STEPS_PER_REV / AW_WHEEL_POSITIONS
        self._max_wheel_position = AW_WHEEL_POSITIONS - 1
        self._max_position_delta = AW_WHEEL_POSITIONS // 2
        self._min_position_delta = -self._max_position_delta
        self._ignore_detent_sensor = ignore_detent_sensor
        self._motion_thread = threading.Thread(target=self._execute_move_on_event, daemon=True)
        self._motion_thread.name = f'AGU wheel motion (0x{id(self._motion_thread):08X})'
        self._motion_thread_running = False
        self._exit_motion_thread = False
        self._motion_event = threading.Event()
        self._move = None
        self._stop_motion = False
        pmd = AGUWheel._pmd
        axis = PMDAxis(1)
        with pmd.lock:
            pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
            pmd.SetSignalSense(axis, PMDSignalSense(0x1805))
            pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.NONE)
            pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
            pmd.SetCaptureSource(axis, PMDCaptureSource.HOME)
            self._motor = Motor(pmd, axis, motor_drive_current, AW_MOTOR_HOLD_CURRENT_AMPS, AW_MOTOR_MICROSTEPPING)
        atexit.register(self._shutdown_wheel)
        log.info(f'AGU wheel has {self.wheel_positions} positions')
        self._motion_thread.start()

    @classmethod
    def get_wheel(
        cls, pmd: PMDAxisInterface, fpga: FPGAInterface) -> typing.Type['AGUWheel']:
        """Retrieves the AGU wheel

        :param pmd: reference to an initialized PMDAxisInterface object
        :param fpga: reference to an initialized FPGAInterface object
        :return: instance of the AGUWheel object
        """
        cls._pmd = pmd
        cls._fpga = fpga
        cls._threading_lock = threading.Lock()
        motor_drive_current = AW_MOTOR_DRIVE_CURRENT_AMPS
        ignore_detent_sensor = False
        try:
            with open(AW_CONFIG_FILE, 'rb') as config_file:
                config = json.load(config_file)['aguwheel']
            motor_drive_current = float(config['motor_drive_current'])
            ignore_detent_sensor = config['ignore_detent_sensor']
        except FileNotFoundError:
            with open(AW_CONFIG_FILE, 'w') as config_file:
                config_file.write(json.dumps(
                    {'aguwheel': {
                        'motor_drive_current': motor_drive_current,
                        'ignore_detent_sensor': ignore_detent_sensor,
                    }}, indent = 4
                ))
        cls._wheel = AGUWheel(cls.__instantiation_key, motor_drive_current, ignore_detent_sensor)
        return cls._wheel

    def _shutdown_wheel(self) -> None:
        """ Releases all system resources used by Filterwheel object and cuts power to filterwheel's motor
        """
        self._exit_motion_thread = True
        self._stop_motion = True
        self._motion_event.set()
        self._motion_thread.join(1)
        log.debug(f'Thread {self._motion_thread.name} complete')
        with AGUWheel._pmd.lock:
            self._motor.power_down()

    def _get_wheel_position(self) -> int:
        """Returns current position of wheel or value 1024-1103 where the value is
            1024 (bit 10) plus the state of the detent sensor (bit 6) and the four position bits
            (bits 3 - 0).

        :return: wheel position or value 1024-1103 where the value is 1024 (bit 10) plus the
                  state of the detent sensor (bit 6) and the four position bits (bits 3 - 0).
        """
        with AGUWheel._fpga.lock:
            position = AGUWheel._fpga.xfer(SPI_COMMAND_READ_AW_POSITION)[2]
        if self._ignore_detent_sensor:
            in_detent = True
        else:
            with AGUWheel._pmd.lock:
                in_detent = not AGUWheel._pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.HOME
        if in_detent:
            if position in AW_POSITION_VALUES:
                return AW_POSITION_VALUES[position]
        elif position == 0:
            return -1
        position = 1024 + position if in_detent else 1024 + 64 + position
        log.warning(f'AGU wheel position value error {position}')
        return position

    def _wait_for_motion_complete(self) -> None:
        """Polls motion controller until commanded wheel move is complete, applies
            hold current and waits for motor to settle

        :raises MotionStopped: if motion was stopped by user request
        """
        pmd = AGUWheel._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        with pmd_lock:
            status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            time.sleep(0.1)
            with pmd_lock:
                status = pmd.GetActivityStatus(axis)
        time.sleep(AW_MOTOR_STOP_TIME_SECS)
        with pmd_lock:
            motor.hold_position()
        time.sleep(AW_MOTOR_SETTLE_TIME_SECS)
        if self._stop_motion:
            raise MotionStopped('stop command received -- motion terminated')

    def _center_in_next_detent(self) -> int:
        """Moves wheel in a forward direction to the center of the next detent

        :raises MotionError: if wheel fails to center in the next detent
        :return wheel position moved into
        """
        pmd = AGUWheel._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        with pmd_lock:
            # if in a detent, move out of it
            in_detent = not pmd.GetSignalStatus(axis) & PMDSignalStatus.HOME
            if in_detent:
                pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE)
                position = self._motor.get_position()
                motor.move_to_position(position + round(self._steps_per_position / 2))
                #motor.move_to_position(position + round(self._steps_per_position * 3 / 4)) ### OXFOCUS HACK
        if in_detent:
            self._wait_for_motion_complete()
        with pmd_lock:
            # move to next detent at 1/4 speed and coast to a stop when the detent is detected
            bitmask = PMDSignalStatus.HOME.value
            value = (bitmask << 16)
            breakpt = PMDBreakpoint.BREAKPOINT1
            pmd.SetBreakpointValue(axis, breakpt, value)
            pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.ABRUPT_STOP, PMDTrigger.SIGNAL_STATUS)
            pmd.GetCaptureValue(axis)  # clear out the capture register
            pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE >> 2)
            pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE >> 2)
            pmd.SetActualPosition(axis, 0)
            motor.move_to_position(round(AW_STEPS_PER_REV))
        self._wait_for_motion_complete()
        with pmd_lock:
            status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1) or not (status & PMDEventStatus.CAPTURE_RECEIVED):
            raise MotionError('center_in_next_detent() could not find a detent')
        with pmd_lock:
            # move a few more steps into the detent
            pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE >> 2)
            pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE >> 2)
            position = self._motor.get_position()
            motor.move_to_position(position + AW_STEPS_INTO_DETECTED_DETENT)
        self._wait_for_motion_complete()
        position = self._get_wheel_position()
        if position < 0 or position > self._max_wheel_position:
            raise MotionError('center_in_next_detent() failed to reach a valid wheel position')
        with pmd_lock:
            motor.set_position(round(self._steps_per_position * position))
        return position

    def _home(self) -> None:
        """Moves wheel in a forward direction to the home position

        :raises MotionError: if wheel fails to move to the home position
        """
        pmd = AGUWheel._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        log.info(f'Homing AGU wheel')
        position = self._center_in_next_detent()
        if position != self._max_wheel_position:
            with pmd_lock:
                pmd.ResetEventStatus(axis, PMDEventStatus(0))
                pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE)
                pmd.SetActualPosition(axis, 0)
                delta = self._max_wheel_position - position
                motor.move_to_position(round(self._steps_per_position * delta))
            self._wait_for_motion_complete()
            position = self._get_wheel_position()
            if position != self._max_wheel_position:
                raise MotionError('home() failed to reach interim position')
        position = self._center_in_next_detent()
        if position != 0:
            raise MotionError('home() failed to reach home position')
        with pmd_lock:
            pmd.SetPosition(axis, 0)
            pmd.ClearPositionError(axis)
        log.info(f'AGU wheel homing complete')

    def _quick_wait_for_motion_complete(self) -> None:
        """Quickly polls motion controller until commanded wheel move is complete and leaves
            motor active

        :raises MotionStopped: if motion was stopped by user request
        """
        pmd = AGUWheel._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        with pmd_lock:
            status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            time.sleep(0.01)
            with pmd_lock:
                status = pmd.GetActivityStatus(axis)
        time.sleep(0.02)
        if self._stop_motion:
            with pmd_lock:
                motor.hold_position()
            raise MotionStopped('stop command received -- motion terminated')

    def _recover_home_position(self) -> None:
        """Get back into home position without the benefit of a detent sensor

        :raises MotionError: if fails to get back into home position
        """
        pmd = AGUWheel._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        log.info(f'Recovering AGU wheel home position')
        position = self._get_wheel_position()
        with pmd_lock:
            pmd.SetActualPosition(axis, 0)
        motor_position = 0
        attempts_left = round(AW_STEPS_PER_REV / AW_MIN_STEPS_PER_POS)
        while position != 0 and attempts_left:
            with pmd_lock:
                pmd.ResetEventStatus(axis, PMDEventStatus(0))
                pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE)
                motor_position += AW_MIN_STEPS_PER_POS
                motor.move_to_position(motor_position)
            self._quick_wait_for_motion_complete()
            position = self._get_wheel_position()
            attempts_left -= 1
        if attempts_left <= 0:
            with pmd_lock:
                motor.hold_position()
            raise MotionError(f"failed to find position 0")
        first_zero = None
        last_zero = None
        with pmd_lock:
            motor_position = motor.get_position()
        attempts_left = round(AW_MIN_STEPS_PER_POS * 2)
        while position == 0 and attempts_left:
            with pmd_lock:
                pmd.ResetEventStatus(axis, PMDEventStatus(0))
                pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE)
                motor_position -= 1
                motor.move_to_position(motor_position)
            self._quick_wait_for_motion_complete()
            position = self._get_wheel_position()
            attempts_left -= 1
        if attempts_left <= 0:
            with pmd_lock:
                motor.hold_position()
            raise MotionError(f"failed to find beginning of position 0")
        first_zero = motor_position + 1
        with pmd_lock:
            motor_position = motor.get_position()
            pmd.ResetEventStatus(axis, PMDEventStatus(0))
            pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE)
            motor.move_to_position(motor_position + round(AW_MIN_STEPS_PER_POS / 2))
        self._quick_wait_for_motion_complete()
        position = self._get_wheel_position()
        if position != 0:
            with pmd_lock:
                motor.hold_position()
            raise MotionError(f"unexpected problem moving to middle of position 0")
        with pmd_lock:
            motor_position = motor.get_position()
        attempts_left = round(AW_MIN_STEPS_PER_POS * 2)
        while position == 0 and attempts_left:
            with pmd_lock:
                pmd.ResetEventStatus(axis, PMDEventStatus(0))
                pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE)
                motor_position += 1
                motor.move_to_position(motor_position)
            self._quick_wait_for_motion_complete()
            position = self._get_wheel_position()
            attempts_left -= 1
        if attempts_left <= 0:
            with pmd_lock:
                motor.hold_position()
            raise MotionError(f"failed to find end of position 0")
        last_zero = motor_position - 1
        motor_position = (first_zero + last_zero) // 2
        with pmd_lock:
            pmd.ResetEventStatus(axis, PMDEventStatus(0))
            pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE)
            motor.move_to_position(motor_position)
        self._wait_for_motion_complete()
        with pmd_lock:
            pmd.SetPosition(axis, 0)
            pmd.ClearPositionError(axis)
        log.info(f'AGU wheel home position recovery complete')

    def _change_position(self, position: int) -> None:
        """Move wheel to the specified position

        :param position: wheel position to move to
        :raises MotionError: if wheel fails to move to the specified position
        """
        pmd = AGUWheel._pmd
        motor = self._motor
        axis = motor.axis
        log.info(f'Changing AGU wheel position to {position}')
        start_position = self._get_wheel_position()
        if start_position < 0 or start_position > self._max_wheel_position:
            if self._ignore_detent_sensor:
                self._recover_home_position()
                start_position = 0
            else:
                start_position = self._center_in_next_detent()
            if start_position < 0 or start_position > self._max_wheel_position:
                raise MotionError('change_position() unable to locate valid position')
        if start_position == position:
            return
        delta = position - start_position
        if delta > self._max_position_delta:
            delta -= self.wheel_positions
        elif delta < self._min_position_delta:
            delta += self.wheel_positions
        with pmd.lock:
            pmd.ResetEventStatus(axis, PMDEventStatus(0))
            pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE)
            target = motor.get_position() + round(self._steps_per_position * delta)
            motor.move_to_position(target)
        self._wait_for_motion_complete()
        current_position = self._get_wheel_position()
        if current_position != position:
            raise MotionError(f'change_position() failed to move from {start_position} to {position}')
        log.info(f'AGU wheel position change to {position} complete')

    def _execute_move_on_event(self) -> None:
        """Method invoked by the run method of the motion thread of the wheel
        """
        log.debug(f'Thread {self._motion_thread.name} starting')
        while not self._exit_motion_thread:
            self._motion_event.wait()
            self._motion_event.clear()
            if self._exit_motion_thread:
                break
            log.debug(f'Thread {self._motion_thread.name} running')
            try:
                if isinstance(self._move, tuple):
                    self._move[0](self._move[1])
                else:
                    self._move()
            except (PMDCommunicationError, SensorError) as ex:
                log.error(f'{ex.__class__.__name__}: {ex}')
            except PMDCommandError as ex:
                log.error(f'{ex.__class__.__name__}: {ex.command} - {ex.message}')
            except MotionError as ex:
                log.warning(f'{ex.__class__.__name__}: {ex}')
            except MotionStopped as ex:
                log.info(f'{ex.__class__.__name__}: {ex}')
            with AGUWheel._threading_lock:
                self._motion_thread_running = False
                self._stop_motion = False

    def get_position(self) -> int:
        """Returns current position of wheel or 808 if the wheel is in motion or
            value 1024-1103 where the value is 1024 (bit 10) plus the state of the detent sensor
            (bit 6) and the four position bits (bits 3 - 0).

        :return: wheel position or 808 if the wheel is in motion or value 1024-1103 where the
                  value is 1024 (bit 10) plus the state of the detent sensor (bit 6) and the four
                  position bits (bits 3 - 0).
        """
        return 808 if self._motion_thread_running else self._get_wheel_position()

    def get_config(self) -> typing.Tuple[float, bool]:
        """Returns current wheel configuration

        :return: wheel motor drive current in amps, True if detent sensor is disabled, otherwise False
        """
        return self._motor.drive_current, self._ignore_detent_sensor

    def home(self) -> bool:
        """Causes wheel to start moving to its home position

        :return: False if wheel is already busy moving, otherwise True
        """
        if self._motion_thread_running:
            return False
        with AGUWheel._threading_lock:
            if self._motion_thread_running:
                return False
            self._motion_thread_running = True
            if self._ignore_detent_sensor:
                self._move = self._recover_home_position
            else:
                self._move = self._home
        self._motion_event.set()
        return True

    def stop(self) -> None:
        """Causes a moving wheel to immediately stop moving
        """
        if not self._motion_thread_running:
            return
        with AGUWheel._threading_lock:
            if not self._motion_thread_running:
                return
            self._stop_motion = True
        pmd = AGUWheel._pmd
        axis = self._motor.axis
        with pmd.lock:
            pmd.SetStopMode(axis, PMDStopMode.ABRUPT_STOP)
            pmd.Update(axis)

    def change_position(self, position: int) -> bool:
        """Causes wheel to start moving to the specified position

        :param position: wheel position to move to
        :return: False if wheel is already busy moving, otherwise True
        """
        if self._motion_thread_running:
            return False
        with AGUWheel._threading_lock:
            if self._motion_thread_running:
                return False
            self._motion_thread_running = True
            self._move = (self._change_position, position)
        self._motion_event.set()
        return True
