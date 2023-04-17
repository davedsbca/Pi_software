import atexit
import time

from fpga import FPGAInterface
from motor import MOTOR_CYCLE_TIME_USECS, Motor
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

# constants, universal
USECS_PER_SEC = 1000000
CRC8_POLYNOMIAL = 0x131  # P(x) = x^8 + x^5 + x^4 + 1 = 100110001

# constants, determined by hardware
AW_MOTOR_STEPS_PER_REV = 400
AW_PULLEY_RATIO = 59.0 / 9.309
AW_WHEEL_POSITIONS = 5
AW_POSITION_VALUES = {0b0001: 4, 0b0010: 3, 0b1000: 1, 0b1001: 2, 0b1111: 0}
#AW_POSITION_VALUES = {0b0001: 0, 0b0010: -1, 0b0011: 1, 0b0100: -1, 0b0101: 2, 0b0110: -1, 0b0111: 3, 0b1000: -1, 0b1001: 4, 0b1111: -1} ### OXFOCUS HACK

# constants, user configurable
AW_MOTOR_DRIVE_CURRENT_AMPS = 0.6
AW_MOTOR_HOLD_CURRENT_AMPS = 0.0
AW_MOTOR_MICROSTEPPING = 64
AW_VELOCITY_STEPS_PER_SEC = 150.0
AW_ACCELERATION_STEPS_PER_SEC_SQUARED = 15.0
AW_MOTOR_STOP_TIME_SECS = 0.2     # time to wait after moving before setting hold current
AW_MOTOR_SETTLE_TIME_SECS = 0.5  # time to wait after setting hold current before reading position

# constants, calculated
AW_STEPS_PER_REV = AW_MOTOR_STEPS_PER_REV * AW_PULLEY_RATIO
AW_VELOCITY_RAW_VALUE = \
    round(AW_VELOCITY_STEPS_PER_SEC * MOTOR_CYCLE_TIME_USECS * AW_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
AW_ACCELERATION_RAW_VALUE = \
    round(AW_ACCELERATION_STEPS_PER_SEC_SQUARED * MOTOR_CYCLE_TIME_USECS * AW_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)

# wheel SPI commands
SPI_COMMAND_READ_AW_POSITION = bytes(b'\x62\x00\x00')


class SensorError(Exception):
    """Indicates an illegal sensor value was detected"""
    pass


class MotionError(Exception):
    """Indicates the wheel failed to move as commanded"""
    pass


class AGUWheel:
    """Represents the AGU wheel

    """
    _pmd = None
    _fpga = None

    def __init__(self):
        self.wheel_positions = AW_WHEEL_POSITIONS
        self._steps_per_position = AW_STEPS_PER_REV / AW_WHEEL_POSITIONS
        self._max_wheel_position = AW_WHEEL_POSITIONS - 1
        self._max_position_delta = AW_WHEEL_POSITIONS // 2
        self._min_position_delta = -self._max_position_delta
        AGUWheel._fpga = FPGAInterface()
        pmd = AGUWheel._pmd = PMDAxisInterface()
        pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)
        axis = PMDAxis(1)
        pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
        pmd.SetSignalSense(axis, PMDSignalSense(0x1805))
        pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.NONE)
        pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
        pmd.SetCaptureSource(axis, PMDCaptureSource.HOME)
        self._motor = Motor(pmd, axis, AW_MOTOR_DRIVE_CURRENT_AMPS, AW_MOTOR_HOLD_CURRENT_AMPS, AW_MOTOR_MICROSTEPPING)
        atexit.register(self._shutdown_wheel)

    def _shutdown_wheel(self) -> None:
        """ Releases all system resources used by AGUWheel object and cuts power to wheel's motor
        """
        self._motor.power_down()

    def _wait_for_motion_complete(self) -> None:
        """Polls motion controller until commanded wheel move is complete
        """
        pmd = AGUWheel._pmd
        motor = self._motor
        axis = motor.axis
        status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            time.sleep(0.1)
            status = pmd.GetActivityStatus(axis)
        time.sleep(AW_MOTOR_STOP_TIME_SECS)
        motor.hold_position()
        time.sleep(AW_MOTOR_SETTLE_TIME_SECS)

    def _get_wheel_position(self) -> int:
        """Returns current position of wheel or value 1024-1103 where the value is
            1024 (bit 10) plus the state of the detent sensor (bit 6) and the four position bits
            (bits 3 - 0).

        :return: wheel position or value 1024-1103 where the value is 1024 (bit 10) plus the
                  state of the detent sensor (bit 6) and the four position bits (bits 3 - 0).
        """
        position = AGUWheel._fpga.xfer(SPI_COMMAND_READ_AW_POSITION)[2]
        in_detent = not AGUWheel._pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.HOME
        if in_detent:
            if position in AW_POSITION_VALUES:
                return AW_POSITION_VALUES[position]
        elif position == 0:
            return -1
        position = 1024 + position if in_detent else 1024 + 64 + position
        return position

    @property
    def in_detent(self) -> bool:
        return not AGUWheel._pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.HOME

    @property
    def position(self) -> int:
        return self._get_wheel_position()

    def center_in_next_detent(self) -> int:
        """Moves wheel in a forward direction to the center of the next detent

        :raises MotionError: if wheel fails to center in the next detent
        :return wheel position moved into
        """
        pmd = AGUWheel._pmd
        motor = self._motor
        axis = motor.axis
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
        # move to next detent at 1/4 speed and coast to a stop when the detent is detected
        bitmask = PMDSignalStatus.HOME.value
        value = (bitmask << 16)
        breakpt = PMDBreakpoint.BREAKPOINT1
        pmd.SetBreakpointValue(axis, breakpt, value)
        pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
        pmd.GetCaptureValue(axis)  # clear out the capture register
        pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE >> 3)
        pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE >> 2)
        pmd.SetActualPosition(axis, 0)
        motor.move_to_position(round(AW_STEPS_PER_REV))
        self._wait_for_motion_complete()
        status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1) or not (status & PMDEventStatus.CAPTURE_RECEIVED):
            raise MotionError('center_in_next_detent() could not find a detent')
        position = self._get_wheel_position()
        if position < 0 or position > self._max_wheel_position:
            raise MotionError('center_in_next_detent() failed to reach a valid wheel position')
        motor.set_position(round(self._steps_per_position * position))
        return position

    def home(self) -> None:
        """Moves wheel in a forward direction to the home position

        :raises MotionError: if wheel fails to move to the home position
        """
        pmd = AGUWheel._pmd
        motor = self._motor
        axis = motor.axis
        position = self.center_in_next_detent()
        if position != self._max_wheel_position:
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
        position = self.center_in_next_detent()
        if position != 0:
            raise MotionError('home() failed to reach home position')
        pmd.SetPosition(axis, 0)
        pmd.ClearPositionError(axis)

    def change_position(self, position: int) -> None:
        """Move wheel to the specified position

        :param position: position to move to
        :raises MotionError: if wheel fails to move to the specified position
        """
        pmd = AGUWheel._pmd
        motor = self._motor
        axis = motor.axis
        start_position = self._get_wheel_position()
        if start_position < 0 or start_position > self._max_wheel_position:
            start_position = self.center_in_next_detent()
            if start_position < 0 or start_position > self._max_wheel_position:
                raise MotionError('change_position() unable to locate valid position')
        if start_position == position:
            return
        delta = position - start_position
        if delta > self._max_position_delta:
            delta -= self.wheel_positions
        elif delta < self._min_position_delta:
            delta += self.wheel_positions
        pmd.ResetEventStatus(axis, PMDEventStatus(0))
        pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE)
        pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE)
        target = motor.get_position() + round(self._steps_per_position * delta)
        motor.move_to_position(target)
        self._wait_for_motion_complete()
        current_position = self._get_wheel_position()
        if current_position < 0 or current_position > self._max_wheel_position:
            raise MotionError(f'change_position() failed to move from {start_position} to {position}')
