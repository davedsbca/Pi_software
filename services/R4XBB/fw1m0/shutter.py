from __future__ import annotations
import atexit
import json
import logging
import subprocess
import threading
import time
import typing

from PY_Motion.main import PMDAxisInterface, PMDCommunicationError
from PY_Motion.commands import PMDCommandError
from PY_Motion.pmd_types import *
from motor import MOTOR_CYCLE_TIME_USECS, MOTOR_ENABLE_TIME_SECS, Motor

# constants, universal
USECS_PER_SEC = 1000000

# constants, determined by hardware
SHUTTER_MOTOR_STEPS_PER_REV = 200
SHUTTER_PULLEY_RATIO = 50.0 / 19.0
SHUTTER_ENCODER_RATIO_COUNTS = 19  # these values are optimal for 256 microstepping only
SHUTTER_ENCODER_RATIO_STEPS = 625  # these values are optimal for 256 microstepping only

# constants, user configurable
SHUTTER_CONFIG_FILE = '/lco/etc/shutter.conf'
SHUTTER_MOTOR_DRIVE_CURRENT_AMPS = 2.0
SHUTTER_MOTOR_HOLD_CURRENT_AMPS = 0.0
SHUTTER_MOTOR_MICROSTEPPING = 256
SHUTTER_VELOCITY_STEPS_PER_SEC = 730.994157
SHUTTER_ACCELERATION_STEPS_PER_SEC_SQUARED = 3.248686
SHUTTER_MOTOR_STOP_TIME_SECS = 0.2     # time to wait after moving before setting hold current
SHUTTER_MOTOR_SETTLE_TIME_SECS = 0.25  # time to wait after setting hold current before reading position
SHUTTER_ACCEPTABLE_POSITION_ERROR_DEGREES = 2.0
SHUTTER_MAX_EXPOSURE_SECS = 12.0 * 60.0 * 60.0

# constants, calculated
SHUTTER_STEPS_PER_REV = SHUTTER_MOTOR_STEPS_PER_REV * SHUTTER_PULLEY_RATIO
SHUTTER_VELOCITY_RAW_VALUE = \
    round(SHUTTER_VELOCITY_STEPS_PER_SEC * MOTOR_CYCLE_TIME_USECS * SHUTTER_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
SHUTTER_ACCELERATION_RAW_VALUE = \
    round(SHUTTER_ACCELERATION_STEPS_PER_SEC_SQUARED * MOTOR_CYCLE_TIME_USECS * SHUTTER_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)

log = logging.getLogger()


class MotionError(Exception):
    """Indicates the focus stage failed to move as commanded"""
    pass


class MotionStopped(Exception):
    """Indicates a commanded focus move was stopped by user request"""
    pass


class Shutter:
    """Represent 1m0 main camera shutter

    Note: a Focus object cannot be instantiated directly.  Use the
    :func:`~focus.Shutter.get_focus` factory method to get the appropriate focus object
    """
    __instantiation_key = object()
    _pmd = None
    _threading_lock = None

    def __init__(
            self, key: object, mechanical_zero_offset: float,
            open_position: float, close_1_position: float, close_2_position: float
        ):
        cls = self.__class__
        if key != cls.__instantiation_key:
            raise TypeError('Shutter instantiation prohibited; use factory method get_shutter')
        self._motor_mechanical_zero_offset = round(mechanical_zero_offset * SHUTTER_STEPS_PER_REV / 360.0)
        self._mechanical_zero_offset = self._motor_mechanical_zero_offset * 360.0 / SHUTTER_STEPS_PER_REV
        self._open_motor_position = round(open_position * SHUTTER_STEPS_PER_REV / 360.0)
        self._open_position = self._open_motor_position * 360.0 / SHUTTER_STEPS_PER_REV
        self._close_1_motor_position = round(close_1_position * SHUTTER_STEPS_PER_REV / 360.0)
        self._close_1_position = self._close_1_motor_position * 360.0 / SHUTTER_STEPS_PER_REV
        self._close_2_motor_position = round(close_2_position * SHUTTER_STEPS_PER_REV / 360.0)
        self._close_2_position = self._close_2_motor_position * 360.0 / SHUTTER_STEPS_PER_REV
        self._motion_thread = threading.Thread(target=self._execute_move_on_event, daemon=True)
        self._motion_thread.name = f'shutter motion (0x{id(self._motion_thread):08X})'
        self._motion_thread_running = False
        self._exit_motion_thread = False
        self._motion_event = threading.Event()
        self._move = None
        self._stop_motion = False
        self._exposing = False
        self._abort_exposure_event = threading.Event()
        self._duration = 0.0
        self._light = False
        self._utstart = 0.0
        self._utstop = 0.0
        self._clock_error = 0.0
        pmd = cls._pmd
        axis = PMDAxis(3)
        with pmd.lock:
            pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
            pmd.SetSignalSense(axis, PMDSignalSense(0x1805))
            pmd.SetEncoderToStepRatio(axis, SHUTTER_ENCODER_RATIO_COUNTS, SHUTTER_ENCODER_RATIO_STEPS)
            pmd.SetEncoderSource(axis, PMDEncoderSource.INCREMENTAL)
            pmd.SetActualPositionUnits(axis, PMDPositionUnits.STEPS)
            pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.NONE)
            pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
            self._motor = \
                Motor(pmd, axis, SHUTTER_MOTOR_DRIVE_CURRENT_AMPS, SHUTTER_MOTOR_HOLD_CURRENT_AMPS, SHUTTER_MOTOR_MICROSTEPPING)
            self._motor.enable_encoder()
        atexit.register(self._shutdown_shutter)
        log.info(f'Shutter initialized on axis {axis.value}')
        self._motion_thread.start()

    @classmethod
    def get_shutter(cls, pmd: PMDAxisInterface) -> Shutter:
        """Retrieves the shutter object

        :param pmd: reference to an initialized PMDAxisInterface object
        :return: reference to a new Shutter object
        """
        cls._pmd = pmd
        cls._threading_lock = threading.Lock()
        mechanical_zero_offset = 0.0
        open_position = -112.1
        close_1_position = 0.0
        close_2_position = -224.2
        try:
            with open(SHUTTER_CONFIG_FILE, 'rb') as config_file:
                config = json.load(config_file)['shutter']
            mechanical_zero_offset = float(config['mechanical_zero_offset'])
            open_position = float(config['open_position'])
            close_1_position = float(config['close_1_position'])
            close_2_position = float(config['close_2_position'])
        except FileNotFoundError:
            with open(SHUTTER_CONFIG_FILE, 'w') as config_file:
                config_file.write(json.dumps(
                    {'shutter': {
                        'mechanical_zero_offset': mechanical_zero_offset,
                        'open_position': open_position,
                        'close_1_position': close_1_position,
                        'close_2_position': close_2_position
                    }}, indent = 4
                ))
        return Shutter(
            cls.__instantiation_key, mechanical_zero_offset, open_position, close_1_position, close_2_position
        )

    def _shutdown_shutter(self) -> None:
        """ Releases all system resources used by Shutter object and cuts power to shutter's motor
        """
        self._exit_motion_thread = True
        self._stop_motion = True
        self._motion_event.set()
        self._motion_thread.join(1)
        log.debug(f'Thread {self._motion_thread.name} complete')
        with self.__class__._pmd.lock:
            self._motor.power_down()
            self._motor.disable_encoder()

    def _wait_for_motion_complete(self) -> None:
        """Polls motion controller until commanded shutter move is complete

        :raises MotionStopped: if motion was stopped by user request
        """
        pmd = self.__class__._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        with pmd_lock:
            status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            time.sleep(0.1)
            with pmd_lock:
                status = pmd.GetActivityStatus(axis)
        time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
        with pmd_lock:
            motor.hold_position()
        time.sleep(SHUTTER_MOTOR_SETTLE_TIME_SECS)
        if self._stop_motion:
            raise MotionStopped('stop command received -- motion terminated')

    def _home(self) -> None:
        """Moves shutter to the home position

        :raises MotionError: if fshutter fails to move to the home position
        """
        pmd = self.__class__._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        log.info(f'Homing shutter')
        # if the shutter is already at the index position, move off it
        with pmd_lock:
            at_index_position = not (pmd.GetSignalStatus(axis) & PMDSignalStatus.ENCODER_INDEX)
            if at_index_position:
                pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE >> 1)
                pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE >> 1)
                pmd.SetActualPosition(axis, 0)
                pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                motor.move_to_position(-round(SHUTTER_STEPS_PER_REV * 0.1))
        if at_index_position:
            self._wait_for_motion_complete()
        with pmd_lock:
            at_index_position = not (pmd.GetSignalStatus(axis) & PMDSignalStatus.ENCODER_INDEX)
        if at_index_position:
            raise MotionError('failed to move off index')
        # move clockwise and coast to a stop when the index is detected
        bitmask = PMDSignalStatus.ENCODER_INDEX.value
        value = (bitmask << 16)
        breakpt = PMDBreakpoint.BREAKPOINT1
        with pmd_lock:
            pmd.SetBreakpointValue(axis, breakpt, value)
            pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
            pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE >> 1)
            pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE >> 1)
            pmd.SetActualPosition(axis, 0)
            pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
            motor.move_to_position(round(SHUTTER_STEPS_PER_REV * 1.1))
        self._wait_for_motion_complete()
        with pmd_lock:
            status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            raise MotionError('failed to detect encoder index moving clockwise')
        # move counterclockwise at 1/4 speed and coast to a stop when the index is detected
        with pmd_lock:
            pmd.SetBreakpointValue(axis, breakpt, value)
            pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
            pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE >> 3)
            pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE >> 2)
            pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
            motor.move_to_position(-round(SHUTTER_STEPS_PER_REV * 1.1))
        self._wait_for_motion_complete()
        with pmd_lock:
            status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            raise MotionError('failed to detect encoder index moving counterclockwise')
        # move clockwise again at 1/16 speed and immediately stop when the index is detected
        with pmd_lock:
            pmd.SetBreakpointValue(axis, breakpt, value)
            pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.ABRUPT_STOP, PMDTrigger.SIGNAL_STATUS)
            pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE >> 5)
            pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE >> 4)
            pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
            motor.move_to_position(round(SHUTTER_STEPS_PER_REV * 1.1))
        self._wait_for_motion_complete()
        with pmd_lock:
            status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            raise MotionError('failed to detect encoder index moving back clockwise')
        # zero position
        with pmd_lock:
            pmd.SetActualPosition(axis, 0)
        # move to mechanical zero offset, if any
        if self._motor_mechanical_zero_offset != 0:
            with pmd_lock:
                pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE >> 1)
                pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE >> 1)
                pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                motor.move_to_position(self._motor_mechanical_zero_offset)
            self._wait_for_motion_complete()
            with pmd_lock:
                pmd.SetActualPosition(axis, 0)
        log.info(f'Shutter homing complete')

    def _change_position(self, position: float) -> None:
        """Move shutter to the specified position

        :param position: position to move to as offset from zero in degrees
        """
        pmd = self.__class__._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        log.info(f'Changing shutter position to {position}')
        with pmd_lock:
            start_position = motor.get_position()
        target_position = round(position * SHUTTER_STEPS_PER_REV / 360.0)
        if start_position == target_position:
            return
        with pmd_lock:
            pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE)
            pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
            motor.move_to_position(target_position)
        self._wait_for_motion_complete()
        with pmd_lock:
            end_position = motor.get_position()
        end_position = end_position * 360.0 / SHUTTER_STEPS_PER_REV
        if abs(position - end_position) > SHUTTER_ACCEPTABLE_POSITION_ERROR_DEGREES:
            log.warning(f'failed to reach position {position}, stopped at {end_position}')
        else:
            log.info(f'Shutter position is now {end_position}')

    def _expose(self, args: typing.Tuple[float, bool]) -> None:
        """Open (or simulate opening) the shutter for the specified duration

        :param args: tuple of two params duration, light
            duration: time for shutter to remain open in seconds
            light: True to open shutter for the duration, otherwise False to leave it closed
        """
        duration, light = args
        log.info(f"{'Exposing' if light else 'Simulating exposure'} for {duration} seconds")
        pmd = self.__class__._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        with pmd_lock:
            position = motor.get_position()
        position = position * 360.0 / SHUTTER_STEPS_PER_REV
        if position > self._open_position:
            closed_shutter_motor_position = self._close_2_motor_position
        else:
            closed_shutter_motor_position = self._close_1_motor_position
        shutter_needs_opening = light and abs(position - self._open_position) > SHUTTER_ACCEPTABLE_POSITION_ERROR_DEGREES
        shutter_needs_closing = shutter_needs_opening or (
                abs(position - self._close_1_position) > SHUTTER_ACCEPTABLE_POSITION_ERROR_DEGREES and
                abs(position - self._close_2_position) > SHUTTER_ACCEPTABLE_POSITION_ERROR_DEGREES
            )
        self._utstart = self._utstop = 0.0
        open_tstart = time.time()
        if shutter_needs_opening:
            self._motion_thread_running = True
            with pmd_lock:
                pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE)
                pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                motor.move_to_position(self._open_motor_position)
                status = pmd.GetActivityStatus(axis)
                while status.in_motion:
                    status = pmd.GetActivityStatus(axis)
                motor.hold_position()
        self._motion_thread_running = False
        self._utstart = time.time()
        elapsed = self._utstart - open_tstart
        if duration > elapsed:
            self._abort_exposure_event.wait(duration - elapsed)
        if shutter_needs_closing:
            self._motion_thread_running = True
            with pmd_lock:
                pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE)
                pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                motor.move_to_position(closed_shutter_motor_position)
                status = pmd.GetActivityStatus(axis)
                while status.in_motion:
                    status = pmd.GetActivityStatus(axis)
                motor.hold_position()
        self._utstop = time.time()
        tracking = subprocess.run(['/usr/bin/chronyc', '-nc', 'tracking'], capture_output=True, text=True).stdout.split(',')
        system_time_offset, root_delay, root_dispersion = float(tracking[4]), float(tracking[10]), float(tracking[11])
        self._clock_error = abs(system_time_offset) + root_dispersion + (0.5 * root_delay)
        with self.__class__._threading_lock:
            self._exposing = False
            self._abort_exposure_event.clear()
        log.info('Exposure complete')

    def _execute_move_on_event(self) -> None:
        """Method invoked by the run method of the motion thread of the shutter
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
            except PMDCommunicationError as ex:
                log.error(f'{ex.__class__.__name__}: {ex}')
            except PMDCommandError as ex:
                log.error(f'{ex.__class__.__name__}: {ex.command} - {ex.message}')
            except MotionError as ex:
                log.warning(f'{ex.__class__.__name__}: {ex}')
            except MotionStopped as ex:
                log.info(f'{ex.__class__.__name__}: {ex}')
            with self.__class__._threading_lock:
                self._motion_thread_running = False
                self._stop_motion = False

    def get_position(self) -> float:
        """Returns current shutter position

        :return: offset of shutter from home position in degrees
        """
        with self.__class__._pmd.lock:
            position = self._motor.get_position()
        return position * 360.0 / SHUTTER_STEPS_PER_REV

    def get_homing(self) -> bool:
        """Returns True if shutter is currently homing

        :return: True if shutter is currently homing
        """
        return self._motion_thread_running and self._move == self._home

    def get_moving(self) -> bool:
        """Returns True if shutter position is currently changing

        :return: True if shutter position is currently changing
        """
        return self._motion_thread_running

    def get_exposing(self) -> bool:
        """Returns True if shutter is currently exposing

        :return: True if shutter is currently exposing
        """
        return self._exposing

    def get_status(self) -> typing.Tuple[bool, bool, bool, bool, float]:
        """Returns status of focus stage

        :return: True if shutter is currently exposing, True if shutter is currently homing,
                 True if shutter position if currently changing, True if shutter is open,
                 offset of shutter from home position in degrees
        """
        homing = self._motion_thread_running and self._move == self._home
        with self.__class__._pmd.lock:
            position = self._motor.get_position()
        position = position * 360.0 / SHUTTER_STEPS_PER_REV
        is_open = abs(position - self._open_position) <= SHUTTER_ACCEPTABLE_POSITION_ERROR_DEGREES
        return self._exposing, homing, self._motion_thread_running, is_open, position

    def get_config(self) -> typing.Tuple[float, float, float, float]:
        """Returns shutter configuration

        :return: shutter offset of zero position from encoder index, open_position,
                 first close position, second close position
        """
        return self._mechanical_zero_offset, self._open_position, self._close_1_position, self._close_2_position

    def get_exposure(self) -> typing.Tuple[float, bool, float, float, float]:
        """Returns information about current or last completed exposure
        :return: duration: length of exposure in seconds
                 light: True if shutter is or was open for the duration, otherwise False
                 utstart: time exposure was started in seconds since the Epoch
                 utstop: time exposure ended in seconds since the Epoch or zero if still in progress
                 clock_error: absolute bound on clock accuracy in seconds
        """
        return self._duration, self._light, self._utstart, self._utstop, self._clock_error

    def home(self) -> typing.Tuple[bool, str]:
        """Causes shutter to start moving to its home position

        :return: False, reason if shutter is already busy otherwise True, ''
        """
        if self._exposing:
            return False, 'exposure in progress'
        if self._motion_thread_running:
            return False, 'shutter is currently in motion'
        with self.__class__._threading_lock:
            if self._exposing:
                return False, 'exposure in progress'
            if self._motion_thread_running:
                return False, 'shutter is currently in motion'
            self._motion_thread_running = True
            self._move = self._home
        self._motion_event.set()
        return True, ''

    def change_position(self, position: float) -> typing.Tuple[bool, str]:
        """Causes shutter to start moving to the specified position

        :param position: shutter position to move to
        :return: False, reason if shutter is already busy otherwise True, ''
        """
        if self._exposing:
            return False, 'exposure in progress'
        if self._motion_thread_running:
            return False, 'shutter is currently in motion'
        with self.__class__._threading_lock:
            if self._exposing:
                return False, 'exposure in progress'
            if self._motion_thread_running:
                return False, 'shutter is currently in motion'
            self._motion_thread_running = True
            self._move = (self._change_position, position)
        self._motion_event.set()
        return True, ''

    def stop(self) -> bool:
        """Causes a moving shutter to immediately stop moving

        :return: False if shutter is exposing otherwise True
        """
        cls = self.__class__
        if self._exposing:
            return False
        if not self._motion_thread_running:
            return True
        with cls._threading_lock:
            if self._exposing:
                return False
            if not self._motion_thread_running:
                return True
            self._stop_motion = True
        pmd = cls._pmd
        axis = self._motor.axis
        with pmd.lock:
            pmd.SetStopMode(axis, PMDStopMode.ABRUPT_STOP)
            pmd.Update(axis)
        return True

    def expose(self, duration: float, light: bool) -> typing.Tuple[bool, str]:
        """Causes shutter to start performing the specified exposure

        :param duration: exposure time in seconds
        :param light: True if shutter is to open, otherwise False
        :return: False, reason if shutter is already busy otherwise True, ''
        """
        if self._exposing:
            return False, 'exposure in progress'
        if self._motion_thread_running:
            return False, 'shutter is currently in motion'
        with self.__class__._threading_lock:
            if self._exposing:
                return False, 'exposure in progress'
            if self._motion_thread_running:
                return False, 'shutter is currently in motion'
            self._exposing = True
            self._move = (self._expose, (duration, light))
        self._duration = duration
        self._light = light
        self._utstop = self._utstart = 0.0
        self._motion_event.set()
        return True, ''

    def stop_exposure(self) -> None:
        """Stops an exposure in progress
        """
        if not self._exposing:
            return
        with self.__class__._threading_lock:
            if not self._exposing:
                return
            self._abort_exposure_event.set()