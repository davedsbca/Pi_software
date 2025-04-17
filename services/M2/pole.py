import atexit

from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *
from motor import MOTOR_CYCLE_TIME_USECS, Motor

# constants, universal
USECS_PER_SEC = 1000000

# constants, determined by hardware
POLE_MM_PER_STEP = 0.003969   # linear motion per full motor step
POLE_LENGTH_MM = 9.0
POLE_ENCODER_RATIO_COUNTS = 10    
POLE_ENCODER_RATIO_STEPS = 1  # full steps not microsteps

# constants, user configurable
POLE_MOTOR_MICROSTEPPING = 256
POLE_VELOCITY_STEPS_PER_SEC = 128.0  # full steps not microsteps
POLE_ACCELERATION_STEPS_PER_SEC_SQUARED = 8.0  # full steps not microsteps
POLE_MOTOR_STOP_TIME_SECS = 0.1     # time to wait after moving before setting hold current
POLE_MOTOR_SETTLE_TIME_SECS = 0.25  # time to wait after setting hold current before reading position
POLE_DISTANCE_TO_MOVE_OFF_LIMIT_MM = 0.2

# constants, calculated
POLE_USTEPS_PER_MM = POLE_MOTOR_MICROSTEPPING / POLE_MM_PER_STEP
POLE_VELOCITY_RAW_VALUE = \
    round(POLE_VELOCITY_STEPS_PER_SEC * MOTOR_CYCLE_TIME_USECS * POLE_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
POLE_ACCELERATION_RAW_VALUE = \
    round(POLE_ACCELERATION_STEPS_PER_SEC_SQUARED * MOTOR_CYCLE_TIME_USECS * POLE_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
POLE_USTEPS_TO_MOVE_OFF_LIMIT = round(POLE_USTEPS_PER_MM * POLE_DISTANCE_TO_MOVE_OFF_LIMIT_MM)

class Pole:
    """Represents an M2 focus/tilt stage pole
    """
    def __init__(
            self, pmd: PMDAxisInterface, axis: PMDAxis,
            motor_drive_current: float, motor_hold_current: float, mechanical_zero_offset: int, name: str
        ):
        self._pmd = pmd
        self.mechanical_zero_offset = mechanical_zero_offset
        self.positive_limit = self.negative_limit = 0
        pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
        pmd.SetSignalSense(axis, PMDSignalSense(0x183d))
        pmd.SetEncoderSource(axis, PMDEncoderSource.INCREMENTAL)
        pmd.SetEncoderToStepRatio(axis, POLE_ENCODER_RATIO_COUNTS, POLE_ENCODER_RATIO_STEPS * POLE_MOTOR_MICROSTEPPING)
        pmd.SetActualPositionUnits(axis, PMDPositionUnits.STEPS)
        pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.ABRUPT_STOP)
        pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.ABRUPT_STOP)
        self._motor = Motor(pmd, axis, motor_drive_current, motor_hold_current, POLE_MOTOR_MICROSTEPPING)
        self._motor.enable_encoder()
        self.name = name

    def shutdown(self) -> None:
        """ Releases all system resources used by the Pole object and cuts power to motors
        """
        self._motor.power_down()
        self._motor.disable_encoder()

    @property
    def axis(self) -> PMDAxis:
        """Returns pole motor axis

        :return: pole motor axis
        """
        return self._motor.axis

    @property
    def position(self) -> int:
        """Returns current pole position

        :return: offset of pole from home position in microsteps
        """
        return self._motor.get_position()

    @position.setter
    def position(self, value: int) -> None:
        """Sets current pole position as offset in microsteps from home position
        """
        self._motor.set_position(value)

    @property
    def at_positive_limit(self) -> bool:
        """Returns True if at positive limit, otherwise False

        :return: True if at positive limit, otherwise False
        """
        return not self._pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.POSITIVE_LIMIT

    @property
    def at_negative_limit(self) -> bool:
        """Returns True if at negative limit, otherwise False

        :return: True if at negative limit, otherwise False
        """
        return not self._pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.NEGATIVE_LIMIT

    def change_position(self, position: int) -> None:
        """Configures pole to move to the specified position

        :param position: microstep position to move to
        """
        pmd = self._pmd
        motor = self._motor
        axis = motor.axis
        pmd.SetAcceleration(axis, POLE_ACCELERATION_RAW_VALUE)
        pmd.SetVelocity(axis, POLE_VELOCITY_RAW_VALUE)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(position)

    def hold_position(self) -> None:
        self._motor.hold_position()

    def seek_index(self, target: int, speed_factor: int, action: PMDAction) ->  None:
        pmd = self._pmd
        motor = self._motor
        axis = motor.axis
        pmd.SetBreakpointValue(axis, PMDBreakpoint.BREAKPOINT1, PMDSignalStatus.ENCODER_INDEX.value << 16)
        pmd.SetBreakpoint(axis, PMDBreakpoint.BREAKPOINT1, axis, action, PMDTrigger.SIGNAL_STATUS)
        pmd.SetAcceleration(axis, POLE_ACCELERATION_RAW_VALUE >> (speed_factor + 1))
        pmd.SetVelocity(axis, POLE_VELOCITY_RAW_VALUE >> speed_factor)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(target)

    def apply_mechanical_zero_offset(self) -> None:
        pmd = self._pmd
        motor = self._motor
        axis = motor.axis
        pmd.SetAcceleration(axis, POLE_ACCELERATION_RAW_VALUE >> 1)
        pmd.SetVelocity(axis, POLE_VELOCITY_RAW_VALUE >> 1)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(self.mechanical_zero_offset)

