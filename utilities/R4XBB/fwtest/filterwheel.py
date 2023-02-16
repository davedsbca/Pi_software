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

###### delta-rho filterwheel ######
#FW_MOTOR_STEPS_PER_REV = 200
#FW_PULLEY_RATIO = 72.0 / 19.0
#FW_FILTER_POSITIONS = 14
#FW_MOTOR_DRIVE_CURRENT_AMPS = 0.35
#FW_VELOCITY_STEPS_PER_SEC = 70.0
#FW_ACCELERATION_STEPS_PER_SEC_SQUARED = 70.0
#FW_MOTOR_SETTLE_TIME_SECS = 0.25  # time to wait after setting hold current before reading position

###### oxfocus filterwheel ######
FW_MOTOR_STEPS_PER_REV = 400
FW_PULLEY_RATIO = 59.0 / 9.309
FW_FILTER_POSITIONS = 10
FW_MOTOR_DRIVE_CURRENT_AMPS = 0.6
FW_VELOCITY_STEPS_PER_SEC = 150.0
FW_ACCELERATION_STEPS_PER_SEC_SQUARED = 15.0
FW_MOTOR_SETTLE_TIME_SECS = 0.5  # time to wait after setting hold current before reading position

# constants, user configurable
FW_MOTOR_HOLD_CURRENT_AMPS = 0.0
FW_MOTOR_MICROSTEPPING = 64
FW_MOTOR_STOP_TIME_SECS = 0.2     # time to wait after moving before setting hold current

# constants, calculated
FW_STEPS_PER_REV = FW_MOTOR_STEPS_PER_REV * FW_PULLEY_RATIO
FW_VELOCITY_RAW_VALUE = \
    round(FW_VELOCITY_STEPS_PER_SEC * MOTOR_CYCLE_TIME_USECS * FW_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
FW_ACCELERATION_RAW_VALUE = \
    round(FW_ACCELERATION_STEPS_PER_SEC_SQUARED * MOTOR_CYCLE_TIME_USECS * FW_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)

# filterwheel SPI commands
SPI_COMMAND_READ_FW_POSITION = bytes(b'\x61\x00\x00'), bytes(b'\x62\x00\x00'), bytes(b'\x63\x00\x00')
SPI_COMMAND_READ_FW_TEMPERATURE = bytes(b'\x69\x00\x00\x00\x00'), bytes(b'\x6A\x00\x00\x00\x00'), bytes(b'\x6A\x00\x00\x00\x00')
SPI_COMMAND_READ_FW_HUMIDITY = bytes(b'\x71\x00\x00\x00\x00'), bytes(b'\x72\x00\x00\x00\x00'), bytes(b'\x72\x00\x00\x00\x00')


class SensorError(Exception):
    """Indicates an illegal sensor value was detected"""
    pass


class MotionError(Exception):
    """Indicates the filterwheel failed to move as commanded"""
    pass


class FilterwheelID(Enum):
    FW1 = 0
    FW2 = 1
    FW3 = 2


FW1 = FilterwheelID.FW1
FW2 = FilterwheelID.FW2
FW3 = FilterwheelID.FW3


class Filterwheel:
    """Represents a filterwheel

    """
    _pmd = None
    _fpga = None

    def __init__(self, fwid: FilterwheelID):
        self.filter_positions = FW_FILTER_POSITIONS
        self._steps_per_position = FW_STEPS_PER_REV / FW_FILTER_POSITIONS
        self._max_filter_position = FW_FILTER_POSITIONS - 1
        self._max_position_delta = FW_FILTER_POSITIONS // 2
        self._min_position_delta = -self._max_position_delta
        Filterwheel._fpga = FPGAInterface()
        pmd = Filterwheel._pmd = PMDAxisInterface()
        pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)
        axis = PMDAxis(fwid.value)
        pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
        pmd.SetSignalSense(axis, PMDSignalSense(0x1805))
        pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.NONE)
        pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
        pmd.SetCaptureSource(axis, PMDCaptureSource.HOME)
        self._motor = Motor(pmd, axis, FW_MOTOR_DRIVE_CURRENT_AMPS, FW_MOTOR_HOLD_CURRENT_AMPS, FW_MOTOR_MICROSTEPPING)
        atexit.register(self._shutdown_filterwheel)

    def _shutdown_filterwheel(self) -> None:
        """ Releases all system resources used by Filterwheel object and cuts power to filterwheel's motor
        """
        self._motor.power_down()

    def _wait_for_motion_complete(self) -> None:
        """Polls motion controller until commanded filterwheel move is complete
        """
        pmd = Filterwheel._pmd
        motor = self._motor
        axis = motor.axis
        status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            time.sleep(0.1)
            status = pmd.GetActivityStatus(axis)
        time.sleep(FW_MOTOR_STOP_TIME_SECS)
        motor.hold_position()
        time.sleep(FW_MOTOR_SETTLE_TIME_SECS)

    def _get_filter_position(self) -> int:
        """Returns current filter position of filterwheel or value 1024-1103 where the value is
            1024 (bit 10) plus the state of the detent sensor (bit 6) and the four position bits
            (bits 3 - 0).

        :return: filter position or value 1024-1103 where the value is 1024 (bit 10) plus the
                  state of the detent sensor (bit 6) and the four position bits (bits 3 - 0).
        """
        position = Filterwheel._fpga.xfer(SPI_COMMAND_READ_FW_POSITION[self._motor.axis.value])[2]
        in_detent = not Filterwheel._pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.HOME
        if in_detent:
            if self.filter_positions > position >= 1:
                return position
            elif position == 0x0F:
                return 0
        if position == 0:
            return -1
        position = 1024 + position if in_detent else 1024 + 64 + position
        return position

    def _validate_crc8_checksum(self, data: list) -> None:
        """Performs CRC8 checksum validation on SHT21 sensor data

        :param data: list of three 8-bit values received from SHT21 sensor
        :raises SensorError: if CRC8 checksum validation fails
        """
        crc = 0
        for i in range(2):
            crc = crc ^ data[i]
            for bit in range(8):
                if crc & 0x80:
                    crc = (crc << 1) ^ CRC8_POLYNOMIAL
                else:
                    crc = crc << 1
        if crc != data[2]:
            raise SensorError(f'bad CRC8 checksum received from SHT21 sensor on filterwheel')

    @property
    def temperature(self) -> float:
        """Retrieves current temperature from filterwheel's SHT21 sensor

        :return: temperature in degrees Celsius
        """
        response = Filterwheel._fpga.xfer(SPI_COMMAND_READ_FW_TEMPERATURE[self._motor.axis.value])
        self._validate_crc8_checksum(response[2:])
        st = (response[2] << 8) + (response[3] & 0xFC)
        return -46.85 + (175.72 * st) / 65536  # temperature conversion formula from SHT21 datasheet

    @property
    def humidity(self) -> float:
        """Retrieves current relative humidity from filterwheel's SHT21 sensor

        :return: percent relative humidity
        """
        response = Filterwheel._fpga.xfer(SPI_COMMAND_READ_FW_HUMIDITY[self._motor.axis.value])
        self._validate_crc8_checksum(response[2:])
        srh = (response[2] << 8) + (response[3] & 0xFC)
        return -6.0 + (125.0 * srh) / 65536  # humidity conversion formula from SHT21 datasheet

    @property
    def in_detent(self) -> bool:
        return not Filterwheel._pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.HOME

    @property
    def position(self) -> int:
        return self._get_filter_position()

    def center_in_next_detent(self) -> int:
        """Moves filterwheel in a forward direction to the center of the next detent

        :raises MotionError: if filterwheel fails to center in the next detent
        :return filterwheel position moved into
        """
        pmd = Filterwheel._pmd
        motor = self._motor
        axis = motor.axis
        # if in a detent, move out of it
        in_detent = not pmd.GetSignalStatus(axis) & PMDSignalStatus.HOME
        if in_detent:
            pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
            position = self._motor.get_position()
            motor.move_to_position(position + round(self._steps_per_position / 2))
        if in_detent:
            self._wait_for_motion_complete()
        # move to next detent at 1/4 speed and coast to a stop when the detent is detected
        bitmask = PMDSignalStatus.HOME.value
        value = (bitmask << 16)
        breakpt = PMDBreakpoint.BREAKPOINT1
        pmd.SetBreakpointValue(axis, breakpt, value)
        pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
        pmd.GetCaptureValue(axis)  # clear out the capture register
        pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE >> 3)
        pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE >> 2)
        pmd.SetActualPosition(axis, 0)
        motor.move_to_position(round(FW_STEPS_PER_REV))
        self._wait_for_motion_complete()
        status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1) or not (status & PMDEventStatus.CAPTURE_RECEIVED):
            raise MotionError('center_in_next_detent() could not find a detent')
        position = self._get_filter_position()
        if position < 0 or position > self._max_filter_position:
            raise MotionError('center_in_next_detent() failed to reach a valid filter position')
        motor.set_position(round(self._steps_per_position * position))
        return position

    def home(self) -> None:
        """Moves filterwheel in a forward direction to the home position

        :raises MotionError: if filterwheel fails to move to the home position
        """
        pmd = Filterwheel._pmd
        motor = self._motor
        axis = motor.axis
        position = self.center_in_next_detent()
        if position != self._max_filter_position:
            pmd.ResetEventStatus(axis, PMDEventStatus(0))
            pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
            pmd.SetActualPosition(axis, 0)
            delta = self._max_filter_position - position
            motor.move_to_position(round(self._steps_per_position * delta))
            self._wait_for_motion_complete()
            position = self._get_filter_position()
            if position != self._max_filter_position:
                raise MotionError('home() failed to reach interim position')
        position = self.center_in_next_detent()
        if position != 0:
            raise MotionError('home() failed to reach home position')
        pmd.SetPosition(axis, 0)
        pmd.ClearPositionError(axis)

    def change_position(self, position: int) -> None:
        """Move filterwheel to the specified filter position

        :param position: filter position to move to
        :raises MotionError: if filterwheel fails to move to the specified position
        """
        pmd = Filterwheel._pmd
        motor = self._motor
        axis = motor.axis
        start_position = self._get_filter_position()
        if start_position < 0 or start_position > self._max_filter_position:
            start_position = self.center_in_next_detent()
            if start_position < 0 or start_position > self._max_filter_position:
                raise MotionError('change_position() unable to locate valid position')
        if start_position == position:
            return
        delta = position - start_position
        if delta > self._max_position_delta:
            delta -= self.filter_positions
        elif delta < self._min_position_delta:
            delta += self.filter_positions
        pmd.ResetEventStatus(axis, PMDEventStatus(0))
        pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
        pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
        target = motor.get_position() + round(self._steps_per_position * delta)
        motor.move_to_position(target)
        self._wait_for_motion_complete()
        current_position = self._get_filter_position()
        if current_position < 0 or current_position > self._max_filter_position:
            raise MotionError(f'change_position() failed to move from {start_position} to {position}')
