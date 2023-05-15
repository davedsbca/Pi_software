from __future__ import annotations
import atexit
import time
import typing

from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *
from motor import MOTOR_CYCLE_TIME_USECS, Motor

# constants, universal
USECS_PER_SEC = 1000000

# constants, determined by hardware
FOCUS_STAGE_LENGTH_MM = 50.0
FOCUS_STAGE_STEPS_PER_MM = 200.0
FOCUS_ENCODER_RATIO_COUNTS = 23    # these values are optimal for 256 microstepping only
FOCUS_ENCODER_RATIO_STEPS = 14955  # these values are optimal for 256 microstepping only

# constants, user configurable
FOCUS_MOTOR_DRIVE_CURRENT_AMPS = 0.8
FOCUS_MOTOR_HOLD_CURRENT_AMPS = 0.0
FOCUS_MOTOR_MICROSTEPPING = 256  # changing this will require recalculating optimal count/step ratio above
FOCUS_VELOCITY_STEPS_PER_SEC = 1000.0
FOCUS_ACCELERATION_STEPS_PER_SEC_SQUARED = 1.0
FOCUS_MOTOR_STOP_TIME_SECS = 0.2     # time to wait after moving before setting hold current
FOCUS_MOTOR_SETTLE_TIME_SECS = 0.25  # time to wait after setting hold current before reading position
FOCUS_MECHANICAL_ZERO_OFFSET_MM = 0.0

# constants, calculated
FOCUS_VELOCITY_RAW_VALUE = \
    round(FOCUS_VELOCITY_STEPS_PER_SEC * MOTOR_CYCLE_TIME_USECS * FOCUS_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
FOCUS_ACCELERATION_RAW_VALUE = \
    round(FOCUS_ACCELERATION_STEPS_PER_SEC_SQUARED * MOTOR_CYCLE_TIME_USECS * FOCUS_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)


class MotionError(Exception):
    """Indicates the focus stage failed to move as commanded"""
    pass


class Focus:
    """Represents a 40mm focus stage
    """
    _pmd = None

    def __init__(self):
        pmd = Focus._pmd = PMDAxisInterface()
        pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)
        axis = PMDAxis(0)
        pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
        pmd.SetSignalSense(axis, PMDSignalSense(0x0835))
        pmd.SetEncoderSource(axis, PMDEncoderSource.INCREMENTAL)
        pmd.SetEncoderToStepRatio(axis, FOCUS_ENCODER_RATIO_COUNTS, FOCUS_ENCODER_RATIO_STEPS)
        pmd.SetActualPositionUnits(axis, PMDPositionUnits.STEPS)
        pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.ABRUPT_STOP)
        pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.ABRUPT_STOP)
        self._motor = Motor(pmd, axis, FOCUS_MOTOR_DRIVE_CURRENT_AMPS, FOCUS_MOTOR_HOLD_CURRENT_AMPS, FOCUS_MOTOR_MICROSTEPPING)
        self._motor.enable_encoder()
        atexit.register(self._shutdown_focus)


    def _shutdown_focus(self) -> None:
        """ Releases all system resources used by Focus object and cuts power to focus stage's motor
        """
        motor = self._motor
        motor.power_down()
        motor.disable_encoder()

    def _wait_for_motion_complete(self) -> None:
        """Polls motion controller until commanded focus move is complete
        """
        pmd = Focus._pmd
        motor = self._motor
        axis = motor.axis
        status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            time.sleep(0.1)
            status = pmd.GetActivityStatus(axis)
        time.sleep(FOCUS_MOTOR_STOP_TIME_SECS)
        motor.hold_position()
        time.sleep(FOCUS_MOTOR_SETTLE_TIME_SECS)

    def home(self) -> None:
        """Moves focus stage to the home position

        :raises MotionError: if focus stage fails to move to the home position
        """
        pmd = Focus._pmd
        motor = self._motor
        axis = motor.axis
        # move to the negative limit
        at_negative_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.NEGATIVE_LIMIT
        if not at_negative_limit:
                pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
                pmd.SetActualPosition(axis, 0)
                motor.move_to_position(-round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
                self._wait_for_motion_complete()
        at_negative_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.NEGATIVE_LIMIT
        if not at_negative_limit:
            raise MotionError('failed to detect negative limit')
        # move towards the positive limit and coast to a stop when the index is detected
        print('Moving toward positive limit looking for index')
        bitmask = PMDSignalStatus.ENCODER_INDEX.value
        value = (bitmask << 16)
        breakpt = PMDBreakpoint.BREAKPOINT1
        pmd.SetBreakpointValue(axis, breakpt, value)
        pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
        pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 1)
        pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
        pmd.SetActualPosition(axis, 0)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
        self._wait_for_motion_complete()
        status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            raise MotionError('failed to detect encoder index moving to positive limit')
        # move towards the negative limit at 1/4 speed and coast to a stop when the index is detected
        print('Moving toward negative limit looking for index')
        pmd.SetBreakpointValue(axis, breakpt, value)
        pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
        pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 3)
        pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE >> 2)
        pmd.SetActualPosition(axis, 0)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(-round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
        self._wait_for_motion_complete()
        status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            raise MotionError('failed to detect encoder index moving to negative limit')
        # move towards the postive limit again at 1/16 speed and immediately stop when the index is detected
        print('Moving toward positive limit again looking for index')
        pmd.SetBreakpointValue(axis, breakpt, value)
        pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.ABRUPT_STOP, PMDTrigger.SIGNAL_STATUS)
        pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 5)
        pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE >> 4)
        pmd.SetActualPosition(axis, 0)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
        self._wait_for_motion_complete()
        status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            raise MotionError('failed to detect encoder index moving back to positive limit')
        # zero position
        pmd.SetActualPosition(axis, 0)
        # move to mechanical zero offset, if any
        if FOCUS_MECHANICAL_ZERO_OFFSET_MM != 0.0:
            print ('moving to mechanical zero offset')
            pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 1)
            pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE >> 1)
            motor.move_to_position(round(FOCUS_MECHANICAL_ZERO_OFFSET_MM * FOCUS_STAGE_STEPS_PER_MM))
            self._wait_for_motion_complete()
            pmd.SetActualPosition(axis, 0)
        print('All done')

    def change_position(
        self, position: float,
        acceleration: int = FOCUS_ACCELERATION_RAW_VALUE, velocity: int = FOCUS_VELOCITY_RAW_VALUE
    ) -> None:
        """Move focus stage to the specified focus position

        :param position: focus position to move to as offset from zero in millimeters
        :raises MotionError: if filterwheel fails to move to the specified position
        """
        pmd = Focus._pmd
        motor = self._motor
        axis = motor.axis
        start_position = motor.get_position()
        signal_status = pmd.GetSignalStatus(axis)
        target_position = round(position * FOCUS_STAGE_STEPS_PER_MM)
        if start_position == target_position:
            return
        if position < start_position and not signal_status & PMDSignalStatus.NEGATIVE_LIMIT:
            raise MotionError('attempt to move into negative limit')
        if position > start_position and not signal_status & PMDSignalStatus.POSITIVE_LIMIT:
            raise MotionError('attempt to move into positive limit')
        pmd.ResetEventStatus(axis, PMDEventStatus(0))
        pmd.SetAcceleration(axis, acceleration)
        pmd.SetVelocity(axis, velocity)
        motor.move_to_position(target_position)
        self._wait_for_motion_complete()

    @property
    def position(self) -> float:
        """Returns current focus position

        :return: offset of focus stage from home position in millimeters
        """
        return self._motor.get_position() / FOCUS_STAGE_STEPS_PER_MM

    def get_status(self) -> typing.Tuple[float, float, bool, bool]:
        """Returns status of focus stage

        :return: offset of home (zero) position from encoder index mark, offset of focus
                 position from zero position, true if focus stage is at the
                 negative limit, true if focus stage is at the positive limit
        """
        pmd = Focus._pmd
        motor = self._motor
        position = motor.get_position() / FOCUS_STAGE_STEPS_PER_MM
        signal_status = pmd.GetSignalStatus(motor.axis)
        at_negative_limit = not signal_status & PMDSignalStatus.NEGATIVE_LIMIT
        at_postive_limit = not signal_status & PMDSignalStatus.POSITIVE_LIMIT
        return position, at_negative_limit, at_postive_limit
