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
FW_MOTOR_STEPS_PER_REV = 400
FW_PULLEY_RATIO = 59.0 / 9.309
FW_FILTER_POSITIONS = 10
FW_MIN_STEPS_PER_POS = 30

# constants, user configurable
FW_CONFIG_FILE = '/lco/etc/filterwheel.conf'
FW_MOTOR_DRIVE_CURRENT_AMPS = 0.6
FW_MOTOR_HOLD_CURRENT_AMPS = 0.0
FW_MOTOR_MICROSTEPPING = 64
FW_VELOCITY_STEPS_PER_SEC = 150.0
FW_ACCELERATION_STEPS_PER_SEC_SQUARED = 15.0
FW_MOTOR_STOP_TIME_SECS = 0.2     # time to wait after moving before setting hold current
FW_MOTOR_SETTLE_TIME_SECS = 0.5   # time to wait after setting hold current before reading position

# constants, calculated
FW_STEPS_PER_REV = FW_MOTOR_STEPS_PER_REV * FW_PULLEY_RATIO
FW_VELOCITY_RAW_VALUE = \
    round(FW_VELOCITY_STEPS_PER_SEC * MOTOR_CYCLE_TIME_USECS * FW_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
FW_ACCELERATION_RAW_VALUE = \
    round(FW_ACCELERATION_STEPS_PER_SEC_SQUARED * MOTOR_CYCLE_TIME_USECS * FW_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)

# filterwheel SPI commands
SPI_COMMAND_READ_FW_POSITION = bytes(b'\x62\x00\x00')
SPI_COMMAND_READ_FW_TEMPERATURE = bytes(b'\x69\x00\x00\x00\x00')
SPI_COMMAND_READ_FW_HUMIDITY = bytes(b'\x71\x00\x00\x00\x00')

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


class Filterwheel:
    """Represents a 10 position filterwheel

    Note: a Filterwheel object cannot be instantiated directly.  The number and type of
    filterwheels is directly tied to the physical hardware present.  Use the
    :func:`~filterwheel.Filterwheel.get_filterwheels` factory method to get an array of
    the appropriate Filterwheel objects
    """
    __instantiation_key = object()
    _pmd = None
    _fpga = None
    _threading_lock = None
    _filterwheels = None

    def __init__(self, key: object, fw_id: int, positions: int, motor_drive_current: float, ignore_detent_sensor: bool):
        if key != Filterwheel.__instantiation_key:
            raise TypeError('Filterwheel instantiation prohibited; use factory method get_filterwheels')
        self._fw_id = fw_id
        self.filter_positions = positions
        self._steps_per_position = FW_STEPS_PER_REV / positions
        self._max_filter_position = positions - 1
        self._max_position_delta = positions // 2
        self._min_position_delta = -self._max_position_delta
        self._ignore_detent_sensor = ignore_detent_sensor
        self._motion_thread = threading.Thread(target=self._execute_move_on_event, daemon=True)
        self._motion_thread.name = f'filterwheel {fw_id} motion (0x{id(self._motion_thread):08X})'
        self._motion_thread_running = False
        self._exit_motion_thread = False
        self._motion_event = threading.Event()
        self._move = None
        self._stop_motion = False
        pmd = Filterwheel._pmd
        axis = PMDAxis(1)
        with pmd.lock:
            pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
            pmd.SetSignalSense(axis, PMDSignalSense(0x1805))
            pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.NONE)
            pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
            pmd.SetCaptureSource(axis, PMDCaptureSource.HOME)
            self._motor = Motor(pmd, axis, motor_drive_current, FW_MOTOR_HOLD_CURRENT_AMPS, FW_MOTOR_MICROSTEPPING)
        with Filterwheel._fpga.lock:
            self._temperature = self._get_temperature()
            self._humidity = self._get_humidity()
        atexit.register(self._shutdown_filterwheel)
        log.info(f'Filterwheel {fw_id} has {self.filter_positions} positions')
        self._motion_thread.start()

    @classmethod
    def get_filterwheels(
        cls, pmd: PMDAxisInterface, fpga: FPGAInterface) -> typing.List['Filterwheel']:
        """Retrieves the available filterwheels

        :param pmd: reference to an initialized PMDAxisInterface object
        :param fpga: reference to an initialized FPGAInterface object
        :return: Array of Filterwheel objects representing the current hardware configuration
        """
        cls._pmd = pmd
        cls._fpga = fpga
        cls._threading_lock = threading.Lock()
        motor_drive_current = FW_MOTOR_DRIVE_CURRENT_AMPS
        ignore_detent_sensor = False
        try:
            with open(FW_CONFIG_FILE, 'rb') as config_file:
                config = json.load(config_file)['filterwheel']
            motor_drive_current = float(config['motor_drive_current'])
            ignore_detent_sensor = config['ignore_detent_sensor']
        except FileNotFoundError:
            with open(FW_CONFIG_FILE, 'w') as config_file:
                config_file.write(json.dumps(
                    {'filterwheel': {
                        'motor_drive_current': motor_drive_current,
                        'ignore_detent_sensor': ignore_detent_sensor,
                    }}, indent = 4
                ))
        cls._filterwheels = [
            Filterwheel(cls.__instantiation_key, 0, FW_FILTER_POSITIONS, motor_drive_current, ignore_detent_sensor)
        ]
        return cls._filterwheels

    def _shutdown_filterwheel(self) -> None:
        """ Releases all system resources used by Filterwheel object and cuts power to filterwheel's motor
        """
        self._exit_motion_thread = True
        self._stop_motion = True
        self._motion_event.set()
        self._motion_thread.join(1)
        log.debug(f'Thread {self._motion_thread.name} complete')
        with Filterwheel._pmd.lock:
            self._motor.power_down()

    def _get_filter_position(self) -> int:
        """Returns current filter position of filterwheel or value 1024-1103 where the value is
            1024 (bit 10) plus the state of the detent sensor (bit 6) and the four position bits
            (bits 3 - 0).

        :return: filter position or value 1024-1103 where the value is 1024 (bit 10) plus the
                  state of the detent sensor (bit 6) and the four position bits (bits 3 - 0).
        """
        with Filterwheel._fpga.lock:
            position = Filterwheel._fpga.xfer(SPI_COMMAND_READ_FW_POSITION)[2]
        if self._ignore_detent_sensor:
            in_detent = True
        else:
            with Filterwheel._pmd.lock:
                in_detent = not Filterwheel._pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.HOME
        if in_detent:
            if self.filter_positions > position >= 1:
                return position
            elif position == 0x0F:
                return 0
        if position == 0:
            return -1
        position = 1024 + position if in_detent else 1024 + 64 + position
        log.warning(f'filterwheel {self._fw_id} position value error {position}')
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
            raise SensorError(f'bad CRC8 checksum received from SHT21 sensor on FW{self._fw_id}')

    def _get_temperature(self) -> float:
        """Retrieves current temperature from filterwheel's SHT21 sensor

        :return: temperature in degrees Celsius
        """
        response = Filterwheel._fpga.xfer(SPI_COMMAND_READ_FW_TEMPERATURE)
        self._validate_crc8_checksum(response[2:])
        st = (response[2] << 8) + (response[3] & 0xFC)
        return -46.85 + (175.72 * st) / 65536  # temperature conversion formula from SHT21 datasheet

    def _get_humidity(self) -> float:
        """Retrieves current relative humidity from filterwheel's SHT21 sensor

        :return: percent relative humidity
        """
        response = Filterwheel._fpga.xfer(SPI_COMMAND_READ_FW_HUMIDITY)
        self._validate_crc8_checksum(response[2:])
        srh = (response[2] << 8) + (response[3] & 0xFC)
        return -6.0 + (125.0 * srh) / 65536  # humidity conversion formula from SHT21 datasheet

    def _wait_for_motion_complete(self) -> None:
        """Polls motion controller until commanded filterwheel move is complete, applies
            hold current and waits for motor to settle

        :raises MotionStopped: if motion was stopped by user request
        """
        pmd = Filterwheel._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        with pmd_lock:
            status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            time.sleep(0.1)
            with pmd_lock:
                status = pmd.GetActivityStatus(axis)
        time.sleep(FW_MOTOR_STOP_TIME_SECS)
        with pmd_lock:
            motor.hold_position()
        time.sleep(FW_MOTOR_SETTLE_TIME_SECS)
        if self._stop_motion:
            raise MotionStopped('stop command received -- motion terminated')

    def _center_in_next_detent(self) -> int:
        """Moves filterwheel in a forward direction to the center of the next detent

        :raises MotionError: if filterwheel fails to center in the next detent
        :return filterwheel position moved into
        """
        pmd = Filterwheel._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        with pmd_lock:
            # if in a detent, move out of it
            in_detent = not pmd.GetSignalStatus(axis) & PMDSignalStatus.HOME
            if in_detent:
                pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
                position = self._motor.get_position()
                motor.move_to_position(position + round(self._steps_per_position / 2))
        if in_detent:
            self._wait_for_motion_complete()
        with pmd_lock:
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
        with pmd_lock:
            status = pmd.GetEventStatus(axis)
        if not (status & PMDEventStatus.BREAKPOINT1) or not (status & PMDEventStatus.CAPTURE_RECEIVED):
            raise MotionError('center_in_next_detent() could not find a detent')
        position = self._get_filter_position()
        if position < 0 or position > self._max_filter_position:
            raise MotionError('center_in_next_detent() failed to reach a valid filter position')
        with pmd_lock:
            motor.set_position(round(self._steps_per_position * position))
        return position

    def _home(self) -> None:
        """Moves filterwheel in a forward direction to the home position

        :raises MotionError: if filterwheel fails to move to the home position
        """
        pmd = Filterwheel._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        log.info(f'Homing filterwheel {self._fw_id}')
        position = self._center_in_next_detent()
        if position != self._max_filter_position:
            with pmd_lock:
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
        position = self._center_in_next_detent()
        if position != 0:
            raise MotionError('home() failed to reach home position')
        with pmd_lock:
            pmd.SetPosition(axis, 0)
            pmd.ClearPositionError(axis)
        log.info(f'Filterwheel {self._fw_id} homing complete')

    def _quick_wait_for_motion_complete(self) -> None:
        """Quickly polls motion controller until commanded filterwheel move is complete and leaves
            motor active

        :raises MotionStopped: if motion was stopped by user request
        """
        pmd = Filterwheel._pmd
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
        pmd = Filterwheel._pmd
        pmd_lock = pmd.lock
        motor = self._motor
        axis = motor.axis
        log.info(f'Recovering filterwheel {self._fw_id} home position')
        position = self._get_filter_position()
        if position == 0:
            with pmd_lock:
                pmd.ResetEventStatus(axis, PMDEventStatus(0))
                pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
                pmd.SetActualPosition(axis, 0)
                motor.move_to_position(round(self._steps_per_position * self._max_filter_position))
            self._wait_for_motion_complete()
            position = self._get_filter_position()
        if position == 0:
            raise MotionError("wheel is not moving")
        with pmd_lock:
            motor_position = motor.get_position()
        attempts_left = round(FW_STEPS_PER_REV / FW_MIN_STEPS_PER_POS)
        while position != self._max_filter_position and attempts_left:
            with pmd_lock:
                pmd.ResetEventStatus(axis, PMDEventStatus(0))
                pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
                motor_position += FW_MIN_STEPS_PER_POS
                motor.move_to_position(motor_position)
            self._quick_wait_for_motion_complete()
            position = self._get_filter_position()
            attempts_left -= 1
        if attempts_left <= 0:
            with pmd_lock:
                motor.hold_position()
            raise MotionError(f"failed to find position {self._max_filter_position}")
        last_position = position
        consecutive_values = 0
        seeking_zero = True
        first_zero = None
        last_zero = None
        with pmd_lock:
            motor_position = motor.get_position()
        attempts_left = round(self._steps_per_position * 2)
        while attempts_left:
            if position == last_position:
                consecutive_values += 1
            else:
                last_position = position
                consecutive_values = 1
            if seeking_zero:
                if position == 0:
                    first_zero = motor_position
                    if consecutive_values > 9:
                        seeking_zero = False
                        first_zero -= (consecutive_values - 1)
                        attempts_left = round(self._steps_per_position - consecutive_values)
                else:
                    first_zero = None
            else: # found zero
                if position == 0:
                    last_zero = motor_position
                else:
                    break;
            with pmd_lock:
                pmd.ResetEventStatus(axis, PMDEventStatus(0))
                pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
                motor_position += 1
                motor.move_to_position(motor_position)
            self._quick_wait_for_motion_complete()
            position = self._get_filter_position()
            attempts_left -= 1
        if attempts_left <= 0 or first_zero is None or last_zero is None:
            with pmd_lock:
                motor.hold_position()
            raise MotionError("unable to recover home position")
        motor_position = (first_zero + last_zero) // 2
        with pmd_lock:
            pmd.ResetEventStatus(axis, PMDEventStatus(0))
            pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
            motor.move_to_position(motor_position)
        self._wait_for_motion_complete()
        with pmd_lock:
            pmd.SetPosition(axis, 0)
            pmd.ClearPositionError(axis)
        log.info(f'Filterwheel {self._fw_id} home position recovery complete')

    def _change_position(self, position: int) -> None:
        """Move filterwheel to the specified filter position

        :param position: filter position to move to
        :raises MotionError: if filterwheel fails to move to the specified position
        """
        pmd = Filterwheel._pmd
        motor = self._motor
        axis = motor.axis
        log.info(f'Changing filterwheel {self._fw_id} position to {position}')
        start_position = self._get_filter_position()
        if start_position < 0 or start_position > self._max_filter_position:
            if self._ignore_detent_sensor:
                self._recover_home_position()
                start_position = 0
            else:
                start_position = self._center_in_next_detent()
            if start_position < 0 or start_position > self._max_filter_position:
                raise MotionError('change_position() unable to locate valid position')
        if start_position == position:
            return
        delta = position - start_position
        if delta > self._max_position_delta:
            delta -= self.filter_positions
        elif delta < self._min_position_delta:
            delta += self.filter_positions
        with pmd.lock:
            pmd.ResetEventStatus(axis, PMDEventStatus(0))
            pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
            pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
            target = motor.get_position() + round(self._steps_per_position * delta)
            motor.move_to_position(target)
        self._wait_for_motion_complete()
        current_position = self._get_filter_position()
        if current_position != position:
            raise MotionError(f'change_position() failed to move from {start_position} to {position}')
        log.info(f'Filterwheel {self._fw_id} position change to {position} complete')

    def _execute_move_on_event(self) -> None:
        """Method invoked by the run method of the motion thread of the filterwheel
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
            with Filterwheel._threading_lock:
                self._motion_thread_running = False
                self._stop_motion = False

    def get_position(self) -> int:
        """Returns current filter position of filterwheel or 808 if the filterwheel is in motion or
            value 1024-1103 where the value is 1024 (bit 10) plus the state of the detent sensor
            (bit 6) and the four position bits (bits 3 - 0).

        :return: filter position or 808 if the filterwheel is in motion or value 1024-1103 where the
                  value is 1024 (bit 10) plus the state of the detent sensor (bit 6) and the four
                  position bits (bits 3 - 0).
        """
        return 808 if self._motion_thread_running else self._get_filter_position()

    def get_environment(self) -> typing.Tuple[float, float]:
        """Returns current temperature and relative humidity readings from filterwheel's sensor

        :return: temperature in degrees Celsius, percent relative humidity
        """
        if not self._motion_thread_running:
            try:
                with Filterwheel._fpga.lock:
                    self._temperature = self._get_temperature()
                    self._humidity = self._get_humidity()
            except SensorError as ex:
                log.error(f'{ex.__class__.__name__}: {ex}')
        return self._temperature, self._humidity

    def get_status(self) -> typing.Tuple[int, float, float]:
        """Returns current position, temperature and relative humidity of filterwheel

        :return: filter position or 808 if the filterwheel is in motion or value 1024-1103 where the
                  value is 1024 (bit 10) plus the state of the detent sensor (bit 6) and the four
                  position bits (bits 3 - 0), temperature in degrees Celsius, percent relative
                  humidity
        """
        if self._motion_thread_running:
            position = 808
        else:
            position = self._get_filter_position()
            try:
                with Filterwheel._fpga.lock:
                    self._temperature = self._get_temperature()
                    self._humidity = self._get_humidity()
            except SensorError as ex:
                log.error(f'{ex.__class__.__name__}: {ex}')
        return position, self._temperature, self._humidity
        
    def get_config(self) -> typing.Tuple[float, bool]:
        """Returns current filterwheel configuration

        :return: filterwheel motor drive current in amps, True if detent sensor is disabled, otherwise False
        """
        return self._motor.drive_current, self._ignore_detent_sensor

    def home(self) -> bool:
        """Causes filterwheel to start moving to its home position

        :return: False if filterwheel is already busy moving, otherwise True
        """
        if self._motion_thread_running:
            return False
        with Filterwheel._threading_lock:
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
        """Causes a moving filterwheel to immediately stop moving
        """
        if not self._motion_thread_running:
            return
        with Filterwheel._threading_lock:
            if not self._motion_thread_running:
                return
            self._stop_motion = True
        pmd = Filterwheel._pmd
        axis = self._motor.axis
        with pmd.lock:
            pmd.SetStopMode(axis, PMDStopMode.ABRUPT_STOP)
            pmd.Update(axis)

    def change_position(self, position: int) -> bool:
        """Causes filterwheel to start moving to the specified position

        :param position: filter position to move to
        :return: False if filterwheel is already busy moving, otherwise True
        """
        if self._motion_thread_running:
            return False
        with Filterwheel._threading_lock:
            if self._motion_thread_running:
                return False
            self._motion_thread_running = True
            self._move = (self._change_position, position)
        self._motion_event.set()
        return True
