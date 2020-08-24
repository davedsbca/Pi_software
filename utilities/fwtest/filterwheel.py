import atexit
import time
import spidev
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

# constants, universal
USECS_PER_SEC = 1000000
CRC8_POLYNOMIAL = 0x131  # P(x) = x^8 + x^5 + x^4 + 1 = 100110001

# constants, determined by hardware
SPI_COMMAND_READ_FW1_POSITION = bytes(b'\x61\x00\x00')
SPI_COMMAND_READ_FW2_POSITION = bytes(b'\x62\x00\x00')
SPI_COMMAND_READ_FW1_TEMPERATURE = bytes(b'\x69\x00\x00\x00\x00')
SPI_COMMAND_READ_FW2_TEMPERATURE = bytes(b'\x6A\x00\x00\x00\x00')
SPI_COMMAND_READ_FW1_HUMIDITY = bytes(b'\x71\x00\x00\x00\x00')
SPI_COMMAND_READ_FW2_HUMIDITY = bytes(b'\x72\x00\x00\x00\x00')
CYCLE_TIME_USECS = 256
MOTOR_CONTROL_IO_BASE_ADDR = 0x00
MOTOR_USTEP_IO_BASE_ADDR = 0x01
MOTOR_CURRENT_IO_BASE_ADDR = 0x02
MOTOR_DRIVE_CURRENT_MIN = 0.0
MOTOR_DRIVE_CURRENT_MAX = 2.5
MOTOR_STEPS_PER_REV = 200
PULLEY_RATIO = 72.0 / 19.0
FW_FILTER_POSITIONS = 14

# constants, user configurable
MOTOR_DRIVE_CURRENT_AMPS = 1.0
MOTOR_HOLD_CURRENT_AMPS = 0.0
MOTOR_MICROSTEPPING = 1
FW_VELOCITY_STEPS_PER_SEC = 70.0
FW_ACCELERATION_STEPS_PER_SEC_SQUARED = 70.0

# constants, calculated
FW_STEPS_PER_REV = MOTOR_STEPS_PER_REV * PULLEY_RATIO
FW_STEPS_PER_POSITION = FW_STEPS_PER_REV / FW_FILTER_POSITIONS
FW_MAX_FILTER_POSITION = FW_FILTER_POSITIONS - 1
FW_MAX_POSITION_DELTA = FW_FILTER_POSITIONS // 2
FW_MIN_POSITION_DELTA = -FW_MAX_POSITION_DELTA
FW_VELOCITY_RAW_VALUE = \
    round(FW_VELOCITY_STEPS_PER_SEC * CYCLE_TIME_USECS * MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
FW_ACCELERATION_RAW_VALUE = \
    round(FW_ACCELERATION_STEPS_PER_SEC_SQUARED * CYCLE_TIME_USECS * MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)


class Microstepping:
    steps = {
        2:   0b0000,
        4:   0b0001,
        8:   0b0010,
        16:  0b0011,
        32:  0b0100,
        64:  0b0101,
        128: 0b0110,
        256: 0b0111,
        5:   0b1000,
        10:  0b1001,
        25:  0b1010,
        50:  0b1011,
        125: 0b1100,
        250: 0b1101,
        1:   0b1110,
        180: 0b1111
    }
    steps = {
        2:   0b1111,
        4:   0b1110,
        8:   0b1101,
        16:  0b1100,
        32:  0b1011,
        64:  0b1010,
        128: 0b1001,
        256: 0b1000,
        5:   0b0111,
        10:  0b0110,
        25:  0b0101,
        50:  0b0100,
        125: 0b0011,
        250: 0b0010,
        1:   0b0001,
        180: 0b0000
    }


    def __init__(self, step: int):
        self._value = Microstepping.steps[step]
        self._step = step

    @property
    def step(self):
        return self._step

    @property
    def value(self):
        return self._value


class MotionError(Exception):
    def __init__(self, message: str):
        self.message = message


class FilterwheelID(Enum):
    FW1 = 0
    FW2 = 1


FW1 = FilterwheelID.FW1
FW2 = FilterwheelID.FW2


class Filterwheel:
    _pmd = None
    _spi = None

    def __init__(self, fwid: FilterwheelID):
        if Filterwheel._pmd is None:
            Filterwheel._pmd = PMDAxisInterface()
            Filterwheel._pmd.SetupAxisInterface_Serial('/dev/ttyAMA0', 115200)
        if Filterwheel._spi is None:
            Filterwheel._spi = spidev.SpiDev()
            Filterwheel._spi.open(0, 1)
            Filterwheel._spi.max_speed_hz = 8333333
        self._axis = axis = PMDAxis(fwid.value)
        Filterwheel._pmd.SetSignalSense(axis, PMDSignalSense(0x0808))
        Filterwheel._pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.NONE)
        Filterwheel._pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
        Filterwheel._pmd.SetCaptureSource(axis, PMDCaptureSource.HOME)
        self._set_motor_microstepping(Microstepping(MOTOR_MICROSTEPPING))
        self._set_motor_current(MOTOR_HOLD_CURRENT_AMPS)
        self._enable_motor(MOTOR_HOLD_CURRENT_AMPS > 0.0)
        atexit.register(self._shutdown_motor)
        print(f'FW_VELOCITY_RAW_VALUE = {FW_VELOCITY_RAW_VALUE}')
        print(f'FW_ACCELERATION_RAW_VALUE = {FW_ACCELERATION_RAW_VALUE}')

    def _enable_motor(self, enable: bool) -> None:
        data = 0x0000 if enable else 0x0003
        Filterwheel._pmd.WriteIO(MOTOR_CONTROL_IO_BASE_ADDR + 4 * self._axis.value, data)
        if enable:
            time.sleep(0.004)

    def _set_motor_current(self, current: float) -> None:
        if current < MOTOR_DRIVE_CURRENT_MIN or current > MOTOR_DRIVE_CURRENT_MAX:
            raise ValueError(
                    f'current = {current} out of range [{MOTOR_DRIVE_CURRENT_MIN} - {MOTOR_DRIVE_CURRENT_MAX}]'
                  )
        data = int(((current - MOTOR_DRIVE_CURRENT_MIN) * 0xFFFF) / (MOTOR_DRIVE_CURRENT_MAX - MOTOR_DRIVE_CURRENT_MIN))
        Filterwheel._pmd.WriteIO(MOTOR_CURRENT_IO_BASE_ADDR + 4 * self._axis.value, data)

    def _set_motor_microstepping(self, microstepping: Microstepping) -> None:
        Filterwheel._pmd.WriteIO(MOTOR_USTEP_IO_BASE_ADDR + 4 * self._axis.value, microstepping.value)

    def _get_motor_position(self) -> int:
        position = Filterwheel._pmd.GetActualPosition(self._axis)
        if MOTOR_MICROSTEPPING == 1:
            return position
        elif position < 0:
            return int ((position - MOTOR_MICROSTEPPING / 2) // MOTOR_MICROSTEPPING)
        return int((position + MOTOR_MICROSTEPPING / 2) // MOTOR_MICROSTEPPING)

    def _move_motor_to_position(self, position: int) -> None:
        axis = self._axis
        pmd = Filterwheel._pmd
        pmd.SetPosition(axis, position * MOTOR_MICROSTEPPING)
        pmd.Update(axis)
        status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            status = pmd.GetActivityStatus(axis)

    def _shutdown_motor(self) -> None:
        self._set_motor_current(MOTOR_DRIVE_CURRENT_MIN)
        self._enable_motor(False)

    def _center_in_next_detent(self) -> None:
        axis = self._axis
        pmd = Filterwheel._pmd

        # if in a detent, move out of it
        status = pmd.GetSignalStatus(axis)
        if not status & PMDSignalStatus.HOME:
            pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
            position = self._get_motor_position()
            self._move_motor_to_position(position + round(FW_STEPS_PER_POSITION / 2))

        # configure BREAKPOINT1 to look for a detent
        bitmask = PMDSignalStatus.HOME.value
        value = (bitmask << 16)
        breakpt = PMDBreakpoint.BREAKPOINT1
        pmd.SetBreakpointValue(axis, breakpt, value)

        # move to next detent at full speed and coast to a stop when the detent is detected
        pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
        pmd.GetCaptureValue(axis)  # clear out the capture register
        pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE >> 1)
        pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
        pmd.SetActualPosition(axis, 0)
        self._move_motor_to_position(round(FW_STEPS_PER_REV))
        status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1) or not (status & PMDEventStatus.CAPTURE_RECEIVED):
            raise MotionError('center_in_next_detent() could not find detent')
        status = pmd.GetSignalStatus(axis)
        if status & PMDSignalStatus.HOME:
            raise MotionError('center_in_next_detent() failed to reach detent')
        detent_start = float(pmd.GetCaptureValue(axis))

        # move out the other side of the detent
        pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
        position = self._get_motor_position()
        self._move_motor_to_position(position + round(FW_STEPS_PER_POSITION / 5))
        status = pmd.GetSignalStatus(axis)
        if not status & PMDSignalStatus.HOME:
            raise MotionError('center_in_next_detent() failed to leave detent')

        # move back to detent at 1/4 speed and coast to a stop
        pmd.ResetEventStatus(axis, PMDEventStatus(0))
        pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
        pmd.GetCaptureValue(axis)  # clear out the capture register
        pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE >> 3)
        pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE >> 2)
        self._move_motor_to_position(0)
        status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1) or not (status & PMDEventStatus.CAPTURE_RECEIVED):
            raise MotionError('center_in_next_detent() could not find detent moving back')
        status = pmd.GetSignalStatus(axis)
        if status & PMDSignalStatus.HOME:
            raise MotionError('center_in_next_detent() failed to move back to detent')
        detent_end = float(pmd.GetCaptureValue(axis))

        # move out the other side of the detent again
        pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE >> 2)
        position = self._get_motor_position()
        self._move_motor_to_position(position - round(FW_STEPS_PER_POSITION / 6))
        status = pmd.GetSignalStatus(axis)
        if not status & PMDSignalStatus.HOME:
            raise MotionError('center_in_next_detent() failed to leave detent')

        # move to center of detent at 1/8 speed and stop
        pmd.ResetEventStatus(axis, PMDEventStatus(0))
        detent_center = (detent_start + detent_end) / 2
        detent_center_in_full_steps = int((detent_center + MOTOR_MICROSTEPPING / 2) // MOTOR_MICROSTEPPING)
        print(f'start = {detent_start}, end = {detent_end}, center = {detent_center}, pos = {detent_center_in_full_steps}')
        pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE >> 3)
        pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE >> 3)
        self._move_motor_to_position(detent_center_in_full_steps)
        status = pmd.GetSignalStatus(axis)
        if status & PMDSignalStatus.HOME:
            raise MotionError('center_in_next_detent() failed to center in detent')

    def _validate_crc8_checksum(self, data: list) -> None:
        crc = 0
        for i in range(2):
            crc = crc ^ data[i]
            for bit in range(8):
                if crc & 0x80:
                    crc = (crc << 1) ^ CRC8_POLYNOMIAL
                else:
                    crc = crc << 1
        if crc != data[2]:
            raise ConnectionError(f'bad CRC8 checksum received from SHT21 sensor on FW{self._axis.value + 1}')

    def get_position(self) -> int:
        command = SPI_COMMAND_READ_FW1_POSITION if self._axis.value == 0 else SPI_COMMAND_READ_FW2_POSITION
        response = Filterwheel._spi.xfer(command)
        position = response[2] ^ 0x0F
        if position == 0:
            position = 0xFF
        elif position == 0x0F:
            position = 0
        return position

    def get_temperature(self) -> float:
        command = SPI_COMMAND_READ_FW1_TEMPERATURE if self._axis.value == 0 else SPI_COMMAND_READ_FW2_TEMPERATURE
        response = Filterwheel._spi.xfer(command)
        self._validate_crc8_checksum(response[2:])
        st = (response[2] << 8) + (response[3] & 0xFC)
        return -46.85 + (175.72 * st) / 65536  # temperature conversion formula from SHT21 datasheet

    def get_humidity(self) -> float:
        command = SPI_COMMAND_READ_FW1_HUMIDITY if self._axis.value == 0 else SPI_COMMAND_READ_FW2_HUMIDITY
        response = Filterwheel._spi.xfer(command)
        self._validate_crc8_checksum(response[2:])
        srh = (response[2] << 8) + (response[3] & 0xFC)
        return -6.0 + (125.0 * srh) / 65536  # humidity conversion formula from SHT21 datasheet

    def is_in_detent(self) -> bool:
        status = Filterwheel._pmd.GetSignalStatus(self._axis)
        return not status & PMDSignalStatus.HOME

    def center_in_next_detent(self) -> None:
        self._set_motor_current(MOTOR_DRIVE_CURRENT_AMPS)
        self._enable_motor(True)
        self._center_in_next_detent()
        self._set_motor_current(MOTOR_HOLD_CURRENT_AMPS)
        if MOTOR_HOLD_CURRENT_AMPS == 0.0:
            self._enable_motor(False)

    def home(self) -> None:
        self._set_motor_current(MOTOR_DRIVE_CURRENT_AMPS)
        self._enable_motor(True)
        axis = self._axis
        pmd = Filterwheel._pmd
        self._center_in_next_detent()
        position = self.get_position()
        if position < 0 or position > FW_MAX_FILTER_POSITION:
            raise MotionError('home() failed to reach valid filterwheel position')
        if position != FW_MAX_FILTER_POSITION:
            pmd.ResetEventStatus(axis, PMDEventStatus(0))
            pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
            pmd.SetActualPosition(axis, 0)
            delta = FW_MAX_FILTER_POSITION - position
            if delta > FW_MAX_POSITION_DELTA:
                delta -= FW_FILTER_POSITIONS
            target = delta * round(FW_STEPS_PER_POSITION) * MOTOR_MICROSTEPPING
            pmd.SetPosition(axis, target)
            pmd.Update(axis)
            status = pmd.GetActivityStatus(axis)
            while status.in_motion:
                status = pmd.GetActivityStatus(axis)
            position = self.get_position()
            if position != FW_MAX_FILTER_POSITION:
                raise MotionError('home() failed to reach interim position')
        self._center_in_next_detent()
        position = self.get_position()
        if position != 0:
            raise MotionError('home() failed to reach home position')
        pmd.SetPosition(axis, 0)
        pmd.ClearPositionError(axis)
        self._set_motor_current(MOTOR_HOLD_CURRENT_AMPS)
        if MOTOR_HOLD_CURRENT_AMPS == 0.0:
            self._enable_motor(False)

    def change_position(self, position: int) -> None:
        self._set_motor_current(MOTOR_DRIVE_CURRENT_AMPS)
        self._enable_motor(True)
        axis = self._axis
        pmd = Filterwheel._pmd
        start_position = self.get_position()
        status = pmd.GetSignalStatus(axis)
        if start_position < 0 or start_position > FW_MAX_FILTER_POSITION or not status & PMDSignalStatus.HOME:
            self._center_in_next_detent()
            start_position = self.get_position()
            if start_position < 0 or start_position > FW_MAX_FILTER_POSITION:
                raise MotionError('change_position() unable to locate valid position')
        if start_position == position:
            return
        pmd.ResetEventStatus(axis, PMDEventStatus(0))
        pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
        pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
        delta = position - start_position
        if delta > FW_MAX_POSITION_DELTA:
            delta -= FW_FILTER_POSITIONS
        elif delta < FW_MIN_POSITION_DELTA:
            delta += FW_FILTER_POSITIONS
        target = pmd.GetActualPosition(axis) + delta * round(FW_STEPS_PER_POSITION) * MOTOR_MICROSTEPPING
        pmd.SetPosition(axis, target)
        pmd.Update(axis)
        status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            status = pmd.GetActivityStatus(axis)
        current_position = self.get_position()
        status = pmd.GetSignalStatus(axis)
        if current_position < 0 or current_position > FW_MAX_FILTER_POSITION or status & PMDSignalStatus.HOME:
            raise MotionError(f'change_position() failed to move from {start_position} to {position}')
        self._set_motor_current(MOTOR_HOLD_CURRENT_AMPS)
        if MOTOR_HOLD_CURRENT_AMPS == 0.0:
            self._enable_motor(False)
