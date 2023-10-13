import atexit
import json
import logging
import threading
import time
import typing
import sys

from fpga import FPGAInterface
from motor import MOTOR_CYCLE_TIME_USECS, Motor
from PY_Motion.main import PMDAxisInterface, PMDCommunicationError
from PY_Motion.commands import PMDCommandError
from PY_Motion.pmd_types import *

# constants, universal
USECS_PER_SEC = 1000000
CRC8_POLYNOMIAL = 0x131  # P(x) = x^8 + x^5 + x^4 + 1 = 100110001

# constants, determined by hardware
FW_MOTOR_STEPS_PER_REV = 200
FW_PULLEY_RATIO = 72.0 / 19.0
FW_POSITION_PARITY_VALUES = [0x1f, 0x21, 0x22, 0x13, 0x24, 0x15, 0x16, 0x27, 0x28, 0x19, 0x1a, 0x2b, 0x1c, 0x2d]

# constants, user configurable
FW_CONFIG_FILE = '/lco/etc/filterwheel.conf'
FW_MOTOR_DRIVE_CURRENT_AMPS = 0.35
FW_MOTOR_HOLD_CURRENT_AMPS = 0.0
FW_MOTOR_MICROSTEPPING = 64
FW_VELOCITY_STEPS_PER_SEC = 70.0
FW_ACCELERATION_STEPS_PER_SEC_SQUARED = 70.0
FW_MOTOR_STOP_TIME_SECS = 0.2     # time to wait after moving before setting hold current
FW_MOTOR_SETTLE_TIME_SECS = 0.25   # time to wait after setting hold current before reading position

# constants, calculated
FW_STEPS_PER_REV = FW_MOTOR_STEPS_PER_REV * FW_PULLEY_RATIO
FW_VELOCITY_RAW_VALUE = \
    round(FW_VELOCITY_STEPS_PER_SEC * MOTOR_CYCLE_TIME_USECS * FW_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)
FW_ACCELERATION_RAW_VALUE = \
    round(FW_ACCELERATION_STEPS_PER_SEC_SQUARED * MOTOR_CYCLE_TIME_USECS * FW_MOTOR_MICROSTEPPING * 65536 / USECS_PER_SEC)

# filterwheel SPI commands
SPI_COMMAND_READ_FW_POSITION = bytes(b'\x61\x00\x00'), bytes(b'\x62\x00\x00')
SPI_COMMAND_READ_FW_TEMPERATURE = bytes(b'\x69\x00\x00\x00\x00'), bytes(b'\x6A\x00\x00\x00\x00')
SPI_COMMAND_READ_FW_HUMIDITY = bytes(b'\x71\x00\x00\x00\x00'), bytes(b'\x72\x00\x00\x00\x00')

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
    """Represents a 9, 11 or 14 position filterwheel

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
    _temperature = -46.85
    _humidity = -6.0

    def __init__(self, key: object, fw_id: int, positions: int):
        cls = self.__class__
        if key != cls.__instantiation_key:
            raise TypeError('Filterwheel instantiation prohibited; use factory method get_filterwheels')
        self._fw_id = fw_id
        self.filter_positions = positions
        if positions == 9:
            positions = 11  # a 9 position filterwheel is really an 11 position filterwheel
        self._steps_per_position = FW_STEPS_PER_REV / positions
        self._max_filter_position = positions - 1
        self._max_position_delta = positions // 2
        self._min_position_delta = -self._max_position_delta
        self._motion_thread = threading.Thread(target=self._execute_move_on_event, daemon=True)
        self._motion_thread.name = f'filterwheel {fw_id} motion (0x{id(self._motion_thread):08X})'
        self._motion_thread_running = False
        self._exit_motion_thread = False
        self._motion_event = threading.Event()
        self._move = None
        self._stop_motion = False
        pmd = cls._pmd
        axis = PMDAxis(fw_id)
        with pmd.lock:
            pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
            pmd.SetSignalSense(axis, PMDSignalSense(0x1805))
            pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.NONE)
            pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
            pmd.SetCaptureSource(axis, PMDCaptureSource.HOME)
            self._motor = Motor(pmd, axis, FW_MOTOR_DRIVE_CURRENT_AMPS, FW_MOTOR_HOLD_CURRENT_AMPS, FW_MOTOR_MICROSTEPPING)
        self._temperature = -46.85
        self._humidity = -6.0
        if 'unittest' not in sys.modules.keys():
            with cls._fpga.lock:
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
        cls._filterwheels = []
        try:
            with open(FW_CONFIG_FILE, 'rb') as config_file:
                config = json.load(config_file)['filterwheels']
        except FileNotFoundError:
            config = [
                {'filterwheel': {
                    'id': 0,
                    'type': {
                        'positions': 14
                }}},
                {'filterwheel': {
                    'id': 1,
                    'type': {
                        'positions': 14
                }}}
            ]
            with open(FW_CONFIG_FILE, 'w') as config_file:
                config_file.write(json.dumps({'filterwheels': config}, indent = 4))
        for filterwheel in config:
            filterwheel = filterwheel['filterwheel']
            fw_id = filterwheel['id']
            positions = filterwheel['type']['positions']
            cls._filterwheels.append(Filterwheel(cls.__instantiation_key, fw_id, positions))
        return cls._filterwheels

    @classmethod
    def _is_motion_conflict(cls, move_list: typing.List[bool]) -> bool:
        """Tests whether any of the indicated filterwheels are already in motion

        :param move_list: list of boolean values, True if there is a desire to move the corresponding filterwheel
        :return: True if any of the filterwheels to be moved are already moving
        """
        move_list_copy = move_list.copy()
        conflict = False
        for fw_id, move in enumerate(move_list_copy):
            if move:
                if cls._filterwheels[fw_id]._motion_thread_running:
                    conflict = True
                else:
                    move_list_copy[fw_id] = False
        if conflict:
            move_list[:] = move_list_copy
        return conflict

    @classmethod
    def _validate_crc8_checksum(cls, data: list) -> None:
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
            raise SensorError('bad CRC8 checksum received from SHT21 sensor')

    def _shutdown_filterwheel(self) -> None:
        """ Releases all system resources used by Filterwheel object and cuts power to filterwheel's motor
        """
        self._exit_motion_thread = True
        self._stop_motion = True
        self._motion_event.set()
        self._motion_thread.join(1)
        log.debug(f'Thread {self._motion_thread.name} complete')
        with self.__class__._pmd.lock:
            self._motor.power_down()

    def _get_temperature(self) -> float:
        """Retrieves current temperature from filterwheel's SHT21 sensor

        :return: temperature in degrees Celsius
        """
        cls = self.__class__
        response = cls._fpga.xfer(SPI_COMMAND_READ_FW_TEMPERATURE[self._fw_id])
        cls._validate_crc8_checksum(response[2:])
        st = (response[2] << 8) + (response[3] & 0xFC)
        return -46.85 + (175.72 * st) / 65536  # temperature conversion formula from SHT21 datasheet

    def _get_humidity(self) -> float:
        """Retrieves current relative humidity from filterwheel's SHT21 sensor

        :return: percent relative humidity
        """
        cls = self.__class__
        response = cls._fpga.xfer(SPI_COMMAND_READ_FW_HUMIDITY[self._fw_id])
        cls._validate_crc8_checksum(response[2:])
        srh = (response[2] << 8) + (response[3] & 0xFC)
        return -6.0 + (125.0 * srh) / 65536  # humidity conversion formula from SHT21 datasheet

    def _get_filter_position(self) -> int:
        """Returns current filter position of filterwheel or value 1024-1151 where the value is
            1024 (bit 10) plus the seven bits: detent (bit 6), even (bit 5), odd (bit 4) and
            four position bits (bits 3 - 0).

        :return: filter position or value 1024-1151 where the value is 1024 (bit 10) plus the
                  seven bits: detent (bit 6), even (bit 5), odd (bit 4) and four position bits
                  (bits 3 - 0).
        """
        cls = self.__class__
        fpga = cls._fpga
        with fpga.lock:
            position = fpga.xfer(SPI_COMMAND_READ_FW_POSITION[self._fw_id])[2]
        pmd = cls._pmd
        with pmd.lock:
            in_detent = not pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.HOME
        if in_detent and position in FW_POSITION_PARITY_VALUES:
            return 0 if position == 0x1F else position & 0x0F
        elif not in_detent and position == 0:
            return -1
        position = 1024 + position if in_detent else 1024 + 64 + position
        log.warning(f'filterwheel {self._fw_id} position value error {position}')
        return position

    def _wait_for_motion_complete(self) -> None:
        """Polls motion controller until commanded filterwheel move is complete, applies
            hold current and waits for motor to settle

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
        pmd = self.__class__._pmd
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
        pmd = self.__class__._pmd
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

    def _change_position(self, position: int, bidirectionally: bool) -> None:
        """Move filterwheel to the specified filter position

        :param position: filter position to move to
        :raises MotionError: if filterwheel fails to move to the specified position
        """
        pmd = self.__class__._pmd
        motor = self._motor
        axis = motor.axis
        log.info(f'Changing filterwheel {self._fw_id} position to {position}')
        start_position = self._get_filter_position()
        if start_position < 0 or start_position > self._max_filter_position:
            start_position = self._center_in_next_detent()
            if start_position < 0 or start_position > self._max_filter_position:
                raise MotionError('change_position() unable to locate valid position')
        if start_position == position:
            return
        if bidirectionally:
            # when moving bidirectionally, the wheel should always move forward into the final
            # position, so first move to the position before the final position
            position = self._max_filter_position if position == 0 else position - 1
        delta = position - start_position
        actual_filter_positions = self._max_filter_position + 1
        if bidirectionally:
            if delta > self._max_position_delta:
                delta -= actual_filter_positions
            elif delta < self._min_position_delta:
                delta += actual_filter_positions
        else:
            if delta < 0:
                delta += actual_filter_positions
        if delta:
            with pmd.lock:
                pmd.ResetEventStatus(axis, PMDEventStatus(0))
                pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
                target = motor.get_position() + round(self._steps_per_position * delta)
                motor.move_to_position(target)
            self._wait_for_motion_complete()
        if bidirectionally:
            # now move forward into the final position
            with pmd.lock:
                pmd.ResetEventStatus(axis, PMDEventStatus(0))
                pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
                pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
                target = motor.get_position() + round(self._steps_per_position)
                motor.move_to_position(target)
            self._wait_for_motion_complete()
            position = 0 if position == self._max_filter_position else position + 1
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
                    self._move[0](self._move[1], self._move[2])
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
            with self.__class__._threading_lock:
                self._motion_thread_running = False
                self._stop_motion = False

    def get_position(self) -> int:
        """Returns current filter position of filterwheel or 808 if the filterwheel is in motion
            or value 1024-1151 where the value is 1024 (bit 10) plus the seven bits: detent (bit 6),
            even (bit 5), odd (bit 4) and four position bits (bits 3 - 0).

        :return: filter position or 808 if the filterwheel is in motion or value 1024-1151 where the
            value is 1024 (bit 10) plus the seven bits: detent (bit 6), even (bit 5), odd (bit 4) and
            four position bits (bits 3 - 0).
        """
        if self._motion_thread_running:
            return 808
        position = self._get_filter_position()
        if self.filter_positions == 9 and position > 0 and position <= self._max_filter_position:
            position -= 1
        return position

    def get_environment(self) -> typing.Tuple[float, float]:
        """Returns current temperature and relative humidity readings from filterwheel's sensor

        :return: temperature in degrees Celsius, percent relative humidity
        """
        cls = self.__class__
        if not self._motion_thread_running:
            try:
                with cls._fpga.lock:
                    self._temperature = self._get_temperature()
                    self._humidity = self._get_humidity()
            except SensorError as ex:
                log.error(f'{ex.__class__.__name__}: {ex}')
        return self._temperature, self._humidity

    def get_status(self) -> typing.Tuple[int, float, float]:
        """Returns current position, temperature and relative humidity of filterwheel

        :return: filter position or 808 if the filterwheel is in motion or value 1024-1151 where the
            value is 1024 (bit 10) plus the seven bits: detent (bit 6), even (bit 5), odd (bit 4) and
            four position bits (bits 3 - 0), temperature in degrees Celsius, percent relative humidity
        """
        cls = self.__class__
        if self._motion_thread_running:
            position = 808
        else:
            position = self._get_filter_position()
            try:
                with cls._fpga.lock:
                    self._temperature = self._get_temperature()
                    self._humidity = self._get_humidity()
            except SensorError as ex:
                log.error(f'{ex.__class__.__name__}: {ex}')
        return position, self._temperature, self._humidity

    def home(self) -> bool:
        """Causes filterwheel to start moving to its home position

        :return: False if filterwheel is already busy moving, otherwise True
        """
        if self._motion_thread_running:
            return False
        with self.__class__._threading_lock:
            if self._motion_thread_running:
                return False
            self._motion_thread_running = True
            self._move = self._home
        self._motion_event.set()
        return True

    def stop(self) -> None:
        """Causes a moving filterwheel to immediately stop moving
        """
        cls = self.__class__
        if not self._motion_thread_running:
            return
        with cls._threading_lock:
            if not self._motion_thread_running:
                return
            self._stop_motion = True
        pmd = cls._pmd
        axis = self._motor.axis
        with pmd.lock:
            pmd.SetStopMode(axis, PMDStopMode.ABRUPT_STOP)
            pmd.Update(axis)

    def change_position(self, position: int, bidirectionally=False) -> bool:
        """Causes filterwheel to start moving to the specified position

        :param position: filter position to move to
        :param bidirectionally: optional, True to allow moving in reverse direction if it requires less position changes
        :return: False if filterwheel is already busy moving, otherwise True
        """
        if self._motion_thread_running:
            return False
        with self.__class__._threading_lock:
            if self._motion_thread_running:
                return False
            self._motion_thread_running = True
            if self.filter_positions == 9 and position != 0:
                position += 1
            self._move = (self._change_position, position, bidirectionally)
        self._motion_event.set()
        return True

    @classmethod
    def home_or_stop_all(cls, home_list: typing.List[bool]) -> bool:
        """Causes all filterwheels to simultaneously start moving to their home positions or stop if currently moving

        :param home_list: list of boolean values where True indicates the corresponding filterwheel is to start moving
                          to its home position and False indicates the corresponding filterwheel is to stop moving
                          immediately
        :return: False if any filterwheel requested to home is already busy moving, otherwise True
        """
        if cls._is_motion_conflict(home_list):
            return False
        with cls._threading_lock:
            if cls._is_motion_conflict(home_list):
                return False
            for fw, home in zip(cls._filterwheels, home_list):
                if home:
                    fw._motion_thread_running = True
                    fw._move = fw._home
                else:
                    if fw._motion_thread_running:
                        fw._stop_motion = True
        for fw, home in zip(cls._filterwheels, home_list):
            if home:
                fw._motion_event.set()
            else:
                if fw._stop_motion:
                    pmd = cls._pmd
                    axis = fw._motor.axis
                    with pmd.lock:
                        pmd.SetStopMode(axis, PMDStopMode.ABRUPT_STOP)
                        pmd.Update(axis)
        return True

    @classmethod
    def position_or_stop_all(cls, position_list: typing.List[int], bidirectional_list: typing.List[bool]) -> bool:
        """Causes all filterwheels to simultaneously start moving to the specified positions or stop if currently moving

        :param position_list: list of integer values where values >= 0 indicate the filter position the corresponding
                              filterwheel is to start moving to and -1 indicates the corresponding filterwheel is
                              to stop moving immediately
        :param bidirectional_list: list of boolean values where True indicates the corresponding filterwheel is allowed
                                   to move in the reverse direction if it requires less position changes
        :return: False if any filterwheel requested to change position is already busy moving, otherwise True
        """
        move_list = [position != -1 for position in position_list]
        if cls._is_motion_conflict(move_list):
            return False
        with cls._threading_lock:
            if cls._is_motion_conflict(move_list):
                return False
            for fw, position, bidirectionally in zip(cls._filterwheels, position_list, bidirectional_list):
                if position != -1:
                    fw._motion_thread_running = True
                    if fw.filter_positions == 9 and position != 0:
                        position += 1
                    fw._move = (fw._change_position, position, bidirectionally)
                else:
                    if fw._motion_thread_running:
                        fw._stop_motion = True
        for fw, position in zip(cls._filterwheels, position_list):
            if position != -1:
                fw._motion_event.set()
            else:
                if fw._stop_motion:
                    pmd = cls._pmd
                    axis = fw._motor.axis
                    with pmd.lock:
                        pmd.SetStopMode(axis, PMDStopMode.ABRUPT_STOP)
                        pmd.Update(axis)
        return True

    def get_sensors(self) -> str:
        """Return status of all filterwheel sensors
        """
        cls = self.__class__
        pmd = cls._pmd
        with pmd.lock:
            dt = 'H' if pmd.GetSignalStatus(self._motor.axis) & PMDSignalStatus.HOME else 'L'
        fpga = cls._fpga
        with fpga.lock:
            position = fpga.xfer(SPI_COMMAND_READ_FW_POSITION[self._fw_id])[2]
        ev = 'L' if position & 32 else 'H'
        od = 'L' if position & 16 else 'H'
        h4 = 'L' if position & 8 else 'H'
        h3 = 'L' if position & 4 else 'H'
        h2 = 'L' if position & 2 else 'H'
        h1 = 'L' if position & 1 else 'H'
        pos = -1 if position == 0 else position & 0x0F
        if pos == 0x0F:
            pos = 0
        if (position == 0 and dt == 'H') or (position in FW_POSITION_PARITY_VALUES and dt =='L'):
            stat = 'GOOD'
        else:
            stat = ' BAD'
        return f' {dt}  {ev}  {od}  {h4}  {h3}  {h2}  {h1} {pos:3} {stat}'
