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
SHUTTER_MOTOR_STEPS_PER_REV = 200
SHUTTER_PULLEY_RATIO = 50.0 / 19.0
SHUTTER_ENCODER_RATIO_COUNTS = 19  # these values are optimal for 256 microstepping only
SHUTTER_ENCODER_RATIO_STEPS = 625  # these values are optimal for 256 microstepping only

# constants, user configuraable
SHUTTER_MOTOR_DRIVE_CURRENT_AMPS = 2.0
SHUTTER_MOTOR_HOLD_CURRENT_AMPS = 0.0
SHUTTER_MOTOR_MICROSTEPPING = 256  # changing this will require recalculating optimal count/step ratio above
SHUTTER_VELOCITY_STEPS_PER_SEC = 730.994157
SHUTTER_ACCELERATION_STEPS_PER_SEC_SQUARED = 3.248686
SHUTTER_MOTOR_STOP_TIME_SECS = 0.2     # time to wait after moving before setting hold current
SHUTTER_MOTOR_SETTLE_TIME_SECS = 0.25  # time to wait after setting hold current before reading position
SHUTTER_MECHANICAL_ZERO_OFFSET_DEG = 0.0

# constants, calculated
SHUTTER_STEPS_PER_REV = SHUTTER_MOTOR_STEPS_PER_REV * SHUTTER_PULLEY_RATIO
SHUTTER_VELOCITY_RAW_VALUE = \
    round(SHUTTER_VELOCITY_STEPS_PER_SEC * MOTOR_CYCLE_TIME_USECS * SHUTTER_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
SHUTTER_ACCELERATION_RAW_VALUE = \
    round(SHUTTER_ACCELERATION_STEPS_PER_SEC_SQUARED * MOTOR_CYCLE_TIME_USECS * SHUTTER_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)


class MotionError(Exception):
    """Indicates the focus stage failed to move as commanded"""
    pass


class Shutter:
    """Represent 1m0 main camera shutter
    """
    _pmd = None

    def __init__(self):
        pmd = Shutter._pmd = PMDAxisInterface()
        pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)
        axis = PMDAxis(3)
        pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
        pmd.SetSignalSense(axis, PMDSignalSense(0x0835))
        pmd.SetEncoderSource(axis, PMDEncoderSource.INCREMENTAL)
        pmd.SetEncoderToStepRatio(axis, SHUTTER_ENCODER_RATIO_COUNTS, SHUTTER_ENCODER_RATIO_STEPS)
        pmd.SetActualPositionUnits(axis, PMDPositionUnits.STEPS)
        pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.NONE)
        pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
        self._motor = Motor(pmd, axis, SHUTTER_MOTOR_DRIVE_CURRENT_AMPS, SHUTTER_MOTOR_HOLD_CURRENT_AMPS, SHUTTER_MOTOR_MICROSTEPPING)
        self._motor.enable_encoder()
        atexit.register(self._shutdown_focus)


    def _shutdown_shutter(self) -> None:
        """ Releases all system resources used by Shutter object and cuts power to shutter motor
        """
        motor = self._motor
        motor.power_down()
        motor.disable_encoder()

    def _wait_for_motion_complete(self) -> None:
        """Polls motion controller until commanded focus move is complete
        """
        pmd = Shutter._pmd
        motor = self._motor
        axis = motor.axis
        status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            time.sleep(0.1)
            status = pmd.GetActivityStatus(axis)
        time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
        motor.hold_position()
        time.sleep(SHUTTER_MOTOR_SETTLE_TIME_SECS)

    def home(self) -> None:
        """Moves shutter to the home (index) position

        :raises MotionError: if shutter fails to move to the home position
        """
        pmd = Shutter._pmd
        motor = self._motor
        axis = motor.axis
        # if the shutter is already at the index position, move off it
        status = pmd.GetSignalStatus(axis)
        if not (status & PMDSignalStatus.ENCODER_INDEX):
            pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE >> 1)
            pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE >> 1)
            pmd.SetActualPosition(axis, 0)
            pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
            motor.move_to_position(-round(SHUTTER_STEPS_PER_REV * 0.1))
            self._wait_for_motion_complete()
        # move clockwise and coast to a stop when the index is detected
        print('Moving clockwise looking for index')
        bitmask = PMDSignalStatus.ENCODER_INDEX.value
        value = (bitmask << 16)
        breakpt = PMDBreakpoint.BREAKPOINT1
        pmd.SetBreakpointValue(axis, breakpt, value)
        pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
        pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE >> 1)
        pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE)
        pmd.SetActualPosition(axis, 0)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(round(SHUTTER_STEPS_PER_REV * 1.1))
        self._wait_for_motion_complete()
        status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            raise MotionError('failed to detect encoder index moving clockwise')
        # move counterclockwise at 1/4 speed and coast to a stop when the index is detected
        print('Moving toward negative limit looking for index')
        pmd.SetBreakpointValue(axis, breakpt, value)
        pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
        pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE >> 3)
        pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE >> 2)
        pmd.SetActualPosition(axis, 0)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(-round(SHUTTER_STEPS_PER_REV * 1.1))
        self._wait_for_motion_complete()
        status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            raise MotionError('failed to detect encoder index moving counterclockwise')
        # move clockwise again at 1/16 speed and immediately stop when the index is detected
        print('Moving toward positive limit again looking for index')
        pmd.SetBreakpointValue(axis, breakpt, value)
        pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.ABRUPT_STOP, PMDTrigger.SIGNAL_STATUS)
        pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE >> 5)
        pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE >> 4)
        pmd.SetActualPosition(axis, 0)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(round(SHUTTER_STEPS_PER_REV * 1.1))
        self._wait_for_motion_complete()
        status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1):
            raise MotionError('failed to detect encoder index moving back clockwise')
        # zero position
        pmd.SetActualPosition(axis, 0)
        # move to mechanical zero offset, if any
        if SHUTTER_MECHANICAL_ZERO_OFFSET_DEG != 0.0:
            print ('moving to mechanical zero offset')
            pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE >> 1)
            pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE >> 1)
            motor.move_to_position(round(SHUTTER_MECHANICAL_ZERO_OFFSET_DEG * SHUTTER_STEPS_PER_REV / 360.0))
            self._wait_for_motion_complete()
            pmd.SetActualPosition(axis, 0)
        print('All done')

    def change_position(self, position: float) -> None:
        """Move shutter to the specified position

        :param position: shutter position to move to as offset from zero in degrees
        :raises MotionError: if shutter fails to move to the specified position
        """
        pmd = Shutter._pmd
        motor = self._motor
        axis = motor.axis
        start_position = motor.get_position()
        signal_status = pmd.GetSignalStatus(axis)
        target_position = round(position * SHUTTER_STEPS_PER_REV / 360.0)
        if start_position == target_position:
            return
        pmd.ResetEventStatus(axis, PMDEventStatus(0))
        pmd.SetAcceleration(axis, SHUTTER_ACCELERATION_RAW_VALUE)
        pmd.SetVelocity(axis, SHUTTER_VELOCITY_RAW_VALUE)
        motor.move_to_position(target_position)
        self._wait_for_motion_complete()
       
    @property
    def position(self) -> float:
        """Returns current shutter position

        :return: offset of shutter from home position in degrees
        """
        return self._motor.get_position() * 360.0 / SHUTTER_STEPS_PER_REV

