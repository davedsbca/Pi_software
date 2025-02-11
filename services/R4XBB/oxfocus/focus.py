from __future__ import annotations
import atexit
import json
import logging
import os
import threading
import time
import typing

from motor import MOTOR_CYCLE_TIME_USECS, Motor
from PY_Motion.main import PMDAxisInterface, PMDCommunicationError
from PY_Motion.commands import PMDCommandError
from PY_Motion.pmd_types import *

# constants, universal
USECS_PER_SEC = 1000000

# constants, determined by hardware
FOCUS_STAGE_LENGTH_MM = 50.0
FOCUS_STAGE_STEPS_PER_MM = 200.0
FOCUS_ENCODER_RATIO_COUNTS = 23    # these values are optimal for 256 microstepping only
FOCUS_ENCODER_RATIO_STEPS = 14955  # these values are optimal for 256 microstepping only

# constants, user configurable
FOCUS_CONFIG_FILE = '/lco/etc/focus.conf'
FOCUS_INDEX_OFFSET_FILE = '/lco/state/index_offset'
FOCUS_MOTOR_DRIVE_CURRENT_AMPS = 0.8
FOCUS_MOTOR_HOLD_CURRENT_AMPS = 0.0
FOCUS_MOTOR_MICROSTEPPING = 256
FOCUS_VELOCITY_STEPS_PER_SEC = 1000.0
FOCUS_ACCELERATION_STEPS_PER_SEC_SQUARED = 1.0
FOCUS_MOTOR_STOP_TIME_SECS = 0.2     # time to wait after moving before setting hold current
FOCUS_MOTOR_SETTLE_TIME_SECS = 0.25  # time to wait after setting hold current before reading position

# constants, calculated
FOCUS_VELOCITY_RAW_VALUE = \
    round(FOCUS_VELOCITY_STEPS_PER_SEC * MOTOR_CYCLE_TIME_USECS * FOCUS_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
FOCUS_ACCELERATION_RAW_VALUE = \
    round(FOCUS_ACCELERATION_STEPS_PER_SEC_SQUARED * MOTOR_CYCLE_TIME_USECS * FOCUS_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)

log = logging.getLogger()


class MotionError(Exception):
    """Indicates the focus stage failed to move as commanded"""
    pass


class MotionStopped(Exception):
    """Indicates a commanded focus move was stopped by user request"""
    pass


class Focus:
    """Represents a 40mm focus stage

    Note: a Focus object cannot be instantiated directly.  Use the
    :func:`~focus.Focus.get_focus` factory method to get the appropriate focus object
    """
    __instantiation_key = object()
    _pmd = None
    _threading_lock = None

    def __init__(self, key: object, motor_drive_current: float, mechanical_zero_offset: float, encoder_disabled: bool):
        if key != Focus.__instantiation_key:
            raise TypeError('Focus instantiation prohibited; use factory method get_focus')
        self._mechanical_zero_offset = mechanical_zero_offset
        self._encoder_disabled = encoder_disabled
        self._motion_thread = threading.Thread(target=self._execute_move_on_event, daemon=True)
        self._motion_thread.name = f'focus motion (0x{id(self._motion_thread):08X})'
        self._motion_thread_running = False
        self._exit_motion_thread = False
        self._motion_event = threading.Event()
        self._move = None
        self._stop_motion = False
        pmd = Focus._pmd
        axis = PMDAxis(0)
        pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
        if encoder_disabled:
            pmd.SetSignalSense(axis, PMDSignalSense(0x0834))
            pmd.SetEncoderToStepRatio(axis, 1, 1)
        else:
            pmd.SetSignalSense(axis, PMDSignalSense(0x0835))
            pmd.SetEncoderToStepRatio(axis, FOCUS_ENCODER_RATIO_COUNTS, FOCUS_ENCODER_RATIO_STEPS)
            pmd.SetEncoderSource(axis, PMDEncoderSource.INCREMENTAL)
        pmd.SetActualPositionUnits(axis, PMDPositionUnits.STEPS)
        pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.ABRUPT_STOP)
        pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.ABRUPT_STOP)
        self._motor = Motor(pmd, axis, motor_drive_current, FOCUS_MOTOR_HOLD_CURRENT_AMPS, FOCUS_MOTOR_MICROSTEPPING)
        self._motor.enable_encoder()
        atexit.register(self._shutdown_focus)
        log.info(f'Focus stage initialized on axis {axis.value}')
        self._motion_thread.start()

    @classmethod
    def get_focus(cls, pmd: PMDAxisInterface) -> Focus:
        """Retrieves the focus stage object

        :param pmd: reference to an initialized PMDAxisInterface object
        :param fpga: reference to an initialized FPGAInterface object
        :return: reference to a new Focus Stage object
        """
        cls._pmd = pmd
        cls._threading_lock = threading.Lock()
        motor_drive_current = FOCUS_MOTOR_DRIVE_CURRENT_AMPS
        mechanical_zero_offset = 0.0
        encoder_disabled = False
        try:
            with open(FOCUS_CONFIG_FILE, 'rb') as config_file:
                config = json.load(config_file)['focus']
            motor_drive_current = float(config['motor_drive_current'])
            mechanical_zero_offset = float(config['mechanical_zero_offset'])
            encoder_disabled = config['encoder_disabled']
        except FileNotFoundError:
            with open(FOCUS_CONFIG_FILE, 'w') as config_file:
                config_file.write(json.dumps(
                    {'focus': {
                        'motor_drive_current': motor_drive_current,
                        'mechanical_zero_offset': mechanical_zero_offset,
                        'encoder_disabled': encoder_disabled
                    }}, indent = 4
                ))
        return Focus(cls.__instantiation_key, motor_drive_current, mechanical_zero_offset, encoder_disabled)

    def _shutdown_focus(self) -> None:
        """ Releases all system resources used by Focus object and cuts power to focus stage's motor
        """
        self._exit_motion_thread = True
        self._stop_motion = True
        self._motion_event.set()
        self._motion_thread.join(1)
        log.debug(f'Thread {self._motion_thread.name} complete')
        self._motor.power_down()
        self._motor.disable_encoder()

    def _wait_for_motion_complete(self) -> None:
        """Polls motion controller until commanded focus move is complete

        :raises MotionStopped: if motion was stopped by user request
        """
        pmd = Focus._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        with pmd_lock:
            status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            time.sleep(0.1)
            with pmd_lock:
                status = pmd.GetActivityStatus(axis)
        time.sleep(FOCUS_MOTOR_STOP_TIME_SECS)
        with pmd_lock:
            motor.hold_position()
        time.sleep(FOCUS_MOTOR_SETTLE_TIME_SECS)
        if self._stop_motion:
            raise MotionStopped('stop command received -- motion terminated')

    def _home(self) -> None:
        """Moves focus stage to the home position

        :raises MotionError: if focus stage fails to move to the home position
        """
        pmd = Focus._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        log.info(f'Homing focus stage')
        # move to the positive limit
        with pmd_lock:
            pmd.SetBreakpoint(axis, PMDBreakpoint.BREAKPOINT1, axis, PMDAction.NONE, PMDTrigger.NONE)
            at_positive_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.POSITIVE_LIMIT
            if not at_positive_limit:
                    pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE)
                    pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
                    pmd.SetActualPosition(axis, 0)
                    pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                    motor.move_to_position(round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
        if not at_positive_limit:
            self._wait_for_motion_complete()
            with pmd_lock:
                at_positive_limit = pmd.GetEventStatus(axis) & PMDEventStatus.POSITIVE_LIMIT
            if not at_positive_limit:
                with pmd_lock:
                    position = motor.get_position() / FOCUS_STAGE_STEPS_PER_MM
                raise MotionError(f'failed to detect positive limit, stopped at {position}')
        # move to the negative limit
        with pmd_lock:
            at_negative_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.NEGATIVE_LIMIT
            if not at_negative_limit:
                    pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE)
                    pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
                    pmd.SetActualPosition(axis, 0)
                    pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                    motor.move_to_position(-round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
        if not at_negative_limit:
            self._wait_for_motion_complete()
            with pmd_lock:
                at_negative_limit = pmd.GetEventStatus(axis) & PMDEventStatus.NEGATIVE_LIMIT
            if not at_negative_limit:
                with pmd_lock:
                    position = motor.get_position() / FOCUS_STAGE_STEPS_PER_MM
                raise MotionError(f'failed to detect negative limit, stopped at {position}')
        if self._encoder_disabled:
            # retrieve the index offset from the last successful home
            try:
                with open(FOCUS_INDEX_OFFSET_FILE, 'r') as index_offset_file:
                    index_offset = float(index_offset_file.readline())
            except (FileNotFoundError, ValueError):
                raise MotionError('unable to obtain valid index offset')
            with pmd_lock:
                pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
                pmd.SetActualPosition(axis, 0)
                pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                motor.move_to_position(round(index_offset * FOCUS_STAGE_STEPS_PER_MM))
            self._wait_for_motion_complete()
            with pmd_lock:
                pmd.SetActualPosition(axis, 0)
        else:
            # move towards the positive limit and coast to a stop when the index is detected
            bitmask = PMDSignalStatus.ENCODER_INDEX.value
            value = (bitmask << 16)
            breakpt = PMDBreakpoint.BREAKPOINT1
            with pmd_lock:
                pmd.SetBreakpointValue(axis, breakpt, value)
                pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
                pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 1)
                pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
                pmd.SetActualPosition(axis, 0)
                pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                motor.move_to_position(round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
            self._wait_for_motion_complete()
            with pmd_lock:
                status = pmd.GetEventStatus(axis)
            if not (status & PMDEventStatus.BREAKPOINT1):
                raise MotionError('failed to detect encoder index moving to positive limit')
            # move towards the negative limit at 1/4 speed and coast to a stop when the index is detected
            with pmd_lock:
                pmd.SetBreakpointValue(axis, breakpt, value)
                pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
                pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 3)
                pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE >> 2)
                pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                motor.move_to_position(-round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
            self._wait_for_motion_complete()
            with pmd_lock:
                status = pmd.GetEventStatus(axis)
            if not (status & PMDEventStatus.BREAKPOINT1):
                raise MotionError('failed to detect encoder index moving to negative limit')
            # move towards the postive limit again at 1/16 speed and immediately stop when the index is detected
            with pmd_lock:
                pmd.SetBreakpointValue(axis, breakpt, value)
                pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.ABRUPT_STOP, PMDTrigger.SIGNAL_STATUS)
                pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 5)
                pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE >> 4)
                pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                motor.move_to_position(round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
            self._wait_for_motion_complete()
            with pmd_lock:
                status = pmd.GetEventStatus(axis)
            if not (status & PMDEventStatus.BREAKPOINT1):
                raise MotionError('failed to detect encoder index moving back to positive limit')
            # save index offset and zero position
            with pmd_lock:
                index_offset = motor.get_position() / FOCUS_STAGE_STEPS_PER_MM
                pmd.SetActualPosition(axis, 0)
            with open(FOCUS_INDEX_OFFSET_FILE, 'w') as index_offset_file:
                index_offset_file.write(f'{index_offset}\n')
        # move to mechanical zero offset, if any
        if self._mechanical_zero_offset != 0.0:
            with pmd_lock:
                pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 1)
                pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE >> 1)
                pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
                motor.move_to_position(round(self._mechanical_zero_offset * FOCUS_STAGE_STEPS_PER_MM))
            self._wait_for_motion_complete()
            with pmd_lock:
                pmd.SetActualPosition(axis, 0)
        log.info(f'Focus homing complete')

    def _change_position(self, position: float) -> None:
        """Move focus stage to the specified focus position

        :param position: focus position to move to as offset from zero in millimeters
        """
        pmd = Focus._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        log.info(f'Changing focus position to {position}')
        with pmd_lock:
            pmd.SetBreakpoint(axis, PMDBreakpoint.BREAKPOINT1, axis, PMDAction.NONE, PMDTrigger.NONE)
            start_position = motor.get_position()
        target_position = round(position * FOCUS_STAGE_STEPS_PER_MM)
        if start_position == target_position:
            return
        with pmd_lock:
            pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
            pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
            motor.move_to_position(target_position)
        self._wait_for_motion_complete()
        with pmd_lock:
            end_position = self._motor.get_position()
        log.info(f'Focus position is now {end_position / FOCUS_STAGE_STEPS_PER_MM}')

    def _execute_move_on_event(self) -> None:
        """Method invoked by the run method of the motion thread of focus stage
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
                if 'into limit' not in ex.message:
                    log.error(f'{ex.__class__.__name__}: {ex.command} - {ex.message}')
                else:
                    pmd = Focus._pmd
                    motor = self._motor
                    axis = motor.axis
                    with pmd.lock:
                        position = motor.get_position() / FOCUS_STAGE_STEPS_PER_MM
                        target = pmd.GetPosition(axis)
                        signal_status = pmd.GetSignalStatus(axis)
                        event_status = pmd.GetEventStatus(axis)
                    if target % FOCUS_MOTOR_MICROSTEPPING > FOCUS_MOTOR_MICROSTEPPING // 2:
                        target = (target // FOCUS_MOTOR_MICROSTEPPING) + 1
                    else:
                        target = target // FOCUS_MOTOR_MICROSTEPPING
                    target = target / FOCUS_STAGE_STEPS_PER_MM
                    if not signal_status & PMDSignalStatus.POSITIVE_LIMIT and not signal_status & PMDSignalStatus.NEGATIVE_LIMIT:
                        limit_msg = 'with both limits triggered'
                    elif not signal_status & PMDSignalStatus.POSITIVE_LIMIT:
                        limit_msg = 'at positive limit'
                    elif not signal_status & PMDSignalStatus.NEGATIVE_LIMIT:
                        limit_msg = 'at negative limit'
                    elif event_status & PMDEventStatus.POSITIVE_LIMIT and event_status & PMDEventStatus.NEGATIVE_LIMIT:
                        limit_msg = 'after stopping when both limits triggered'
                    elif event_status & PMDEventStatus.POSITIVE_LIMIT:
                        limit_msg = 'after stopping due to positive limit'
                    elif event_status & PMDEventStatus.NEGATIVE_LIMIT:
                        limit_msg = 'after stopping due to negative limit'
                    else:
                        limit_msg = 'for some inexplicable reason'
                    log.error(
                        f'{ex.__class__.__name__}: {ex.command} - {ex.message}'
                        f' moving from {position} to {target} {limit_msg}'
                    )
            except MotionError as ex:
                log.warning(f'{ex.__class__.__name__}: {ex}')
            except MotionStopped as ex:
                log.info(f'{ex.__class__.__name__}: {ex}')
            with Focus._threading_lock:
                self._motion_thread_running = False
                self._stop_motion = False

    def get_position(self) -> float:
        """Returns current focus position

        :return: offset of focus stage from home position in millimeters
        """
        with Focus._pmd.lock:
            position = self._motor.get_position()
        return position / FOCUS_STAGE_STEPS_PER_MM

    def get_homing(self) -> bool:
        """Returns true if focus stage is currently homing

        :return: true if focus stage is currently homing
        """
        return self._motion_thread_running and self._move == self._home

    def get_moving(self) -> bool:
        """Returns true if focus position is currently changing

        :return: true if focus position is currently changing
        """
        return self._motion_thread_running and self._move != self._home

    def get_status(self) -> typing.Tuple[float, bool, bool, bool, bool]:
        """Returns status of focus stage

        :return: offset of focus position from zero position, true if focus is currently homing,
                 true if focus position if currently changing, true if focus stage is at the
                 negative limit, true if focus stage is at the positive limit
        """
        pmd = Focus._pmd
        motor = self._motor
        with pmd.lock:
            position = motor.get_position() / FOCUS_STAGE_STEPS_PER_MM
            signal_status = pmd.GetSignalStatus(motor.axis)
        homing = self._motion_thread_running and self._move == self._home
        moving = self._motion_thread_running and self._move != self._home
        at_negative_limit = not signal_status & PMDSignalStatus.NEGATIVE_LIMIT
        at_postive_limit = not signal_status & PMDSignalStatus.POSITIVE_LIMIT
        return position, homing, moving, at_negative_limit, at_postive_limit

    def get_config(self) -> typing.Tuple[float, float, bool]:
        """Returns focus stage configuration

        :return: focus stage motor drive current, offset of zero position from encoder index,
                true if the encoder has been disabled
        """
        return self._motor.drive_current, self._mechanical_zero_offset, self._encoder_disabled

    def home(self) -> bool:
        """Causes focus stage to start moving to its home position

        :return: False if focus stage is already busy moving, otherwise True
        """
        if self._motion_thread_running:
            return False
        with Focus._threading_lock:
            if self._motion_thread_running:
                return False
            self._motion_thread_running = True
            self._move = self._home
        self._motion_event.set()
        return True

    def stop(self) -> None:
        """Causes a moving focus stage to immediately stop moving
        """
        if not self._motion_thread_running:
            return
        with Focus._threading_lock:
            if not self._motion_thread_running:
                return
            self._stop_motion = True
        pmd = Focus._pmd
        axis = self._motor.axis
        with pmd.lock:
            pmd.SetStopMode(axis, PMDStopMode.ABRUPT_STOP)
            pmd.Update(axis)

    def change_position(self, position: float) -> typing.Tuple[bool, str]:
        """Causes focus stage to start moving to the specified position

        :param position: focus position to move to
        :return: False if focus stage is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        pmd = Focus._pmd
        motor = self._motor
        with pmd.lock:
            current_position = motor.get_position() / FOCUS_STAGE_STEPS_PER_MM
            signal_status = pmd.GetSignalStatus(motor.axis)
        if (not signal_status & PMDSignalStatus.NEGATIVE_LIMIT) and position < current_position:
            return False, 'attempt to move into negative limit'
        if (not signal_status & PMDSignalStatus.POSITIVE_LIMIT) and position > current_position:
            return False, 'attempt to move into positive limit'
        if self._motion_thread_running:
            return False, 'focus stage is currently in motion'
        with Focus._threading_lock:
            if self._motion_thread_running:
                return False, 'focus stage is currently in motion'
            self._motion_thread_running = True
            self._move = (self._change_position, position)
        self._motion_event.set()
        return True, ''

