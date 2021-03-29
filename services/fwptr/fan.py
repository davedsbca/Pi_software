import json
import threading
import typing

from spidev import SpiDev

# constants, determined by hardware
MAX_FAN_COUNT = 3
FAN_VDC_MIN_RAW_VALUE = 0x3f
FAN_TAC_MIN_RAW_VALUE = 0x14d

# constants, user configuration
FAN_CONFIG_FILE = '/lco/etc/fan.conf'
FAN_CONFIG = {"fans": []}
list_fan = FAN_CONFIG['fans']
for id_fan in range(MAX_FAN_COUNT):
    list_fan.append(
        {'fan': {
            'id': id_fan,
            'type': {
                'pins': 2,
                'vdc': 0.0,
                'speed_ctrl': 'none'
            },
            'settings': {
                'enabled': False,
                'speed_percent': 0,
        }}}
    )
del id_fan
del list_fan

# fan SPI commands
SPI_COMMAND_GET_FAN_VDC = bytes(b'\x41\x00\x00'), bytes(b'\x42\x00\x00'), bytes(b'\x43\x00\x00')
SPI_COMMAND_SET_FAN_VDC = bytearray(b'\x45\x00'), bytearray(b'\x46\x00'), bytearray(b'\x47\x00')
SPI_COMMAND_GET_FAN_TAC = bytes(b'\x49\x00\x00\x00'), bytes(b'\x4A\x00\x00\x00'), bytes(b'\x4B\x00\x00\x00')
SPI_COMMAND_GET_FAN_PWM = bytes(b'\x51\x00\x00'), bytes(b'\x52\x00\x00'), bytes(b'\x53\x00\x00')
SPI_COMMAND_SET_FAN_PWM = bytearray(b'\x55\x00'), bytearray(b'\x56\x00'), bytearray(b'\x57\x00')


class Fan:
    """Represents a 2, 3 or 4 pin fan with an operating voltage between 5 and 20 VDC
    and optional TAC and speed control

    Note: a Fan object cannot be instantiated directly.  The number and type of
    fans is directly tied to the physical hardware present.  Use the
    :func:`~fan.Fan.get_fans` factory method to get an array of the appropriate Fan objects
    """
    __instantiation_key = object()
    _spi = None
    _spi_lock = None
    _fans = None

    def __init__(
        self, key: object, fan_id: int, pins: int, vdc: float, speed_ctrl: str, enabled: bool, speed_percent: int
    ):
        if key != Fan.__instantiation_key:
            raise TypeError('Fan instantiation prohibited; use factory method get_fans')
        self.id = fan_id
        self.pins = pins
        self.vdc = vdc
        self.speed_ctrl = speed_ctrl
        with Fan._spi_lock:
            response = Fan._spi.xfer(SPI_COMMAND_GET_FAN_VDC[self.id])
        self.enabled = response[2] != FAN_VDC_MIN_RAW_VALUE
        if self.enabled == enabled:
            if speed_ctrl == 'none':
                self.speed_percent = 100 if self.enabled else 0
            else:
                self.speed_percent = -1  # force change_fan_settings to update self.speed_percent
        self.change_fan_settings(enabled, speed_percent)

    @classmethod
    def get_fans(cls, spi: SpiDev, spi_lock: threading.Lock) -> typing.List['Fan']:
        """Retrieves the available fans

        :param spi: reference to an initialized SpiDev object
        :param spi_lock: threading lock to serialize access to the SpiDev object
        :return: Array of Fan objects representing the current hardware configuration
        """
        cls._spi = spi
        cls._spi_lock = spi_lock
        cls._fans = []
        with open(FAN_CONFIG_FILE, 'r') as config_file:
            config = json.load(config_file)
        for fan in config['fans']:
            fan = fan['fan']
            fan_id = fan['id']
            type_dict = fan['type']
            pins = type_dict['pins']
            vdc = type_dict['vdc']
            speed_ctrl = type_dict['speed_ctrl']
            settings_dict = fan['settings']
            enabled = settings_dict['enabled']
            speed_percent = settings_dict['speed_percent']
            cls._fans.append(Fan(cls.__instantiation_key, fan_id, pins, vdc, speed_ctrl, enabled, speed_percent))
        return cls._fans

    @classmethod
    def save_configuration(cls) -> None:
        """Stores the current fan settings in persistent storage
        """
        for fan, config in zip(cls._fans, FAN_CONFIG['fans']):
            config = config['fan']
            config['id'] = fan.id
            type_dict = config['type']
            type_dict['pins'] = fan.pins
            type_dict['vdc'] = fan.vdc
            type_dict['speed_ctrl'] = fan.speed_ctrl
            settings_dict = config['settings']
            settings_dict['enabled'] = fan.enabled
            settings_dict['speed_percent'] = fan.speed_percent
        with open(FAN_CONFIG_FILE, 'w') as config_file:
            json.dump(FAN_CONFIG, config_file, indent=2)

    @staticmethod
    def _vdc_to_raw_value(vdc: float) -> int:
        """Converts VDC to raw DAC register value

        :param vdc: DC voltage in volts
        :return: DAC register byte value
        """
        if vdc == 0.0:
            return FAN_VDC_MIN_RAW_VALUE
        x = 63 + round((1.52 - vdc) / 0.1711)
        return x if x >= 0 else 128 + x

    @staticmethod
    def _raw_value_to_vdc(raw_value: int) -> float:
        """Converts raw DAC register value to VDC

        :param raw_value: DAC register byte value
        :return: DC voltage in volts
        """
        if raw_value == FAN_VDC_MIN_RAW_VALUE:
            return 0.0
        x = raw_value if raw_value < FAN_VDC_MIN_RAW_VALUE else raw_value - 128
        return (63 - x) * 0.1711 + 1.52

    def get_rpm(self) -> int:
        """Retrieves current fan speed from TAC sensor

        :return: current fan speed in revolutions per minute
        """
        if self.pins == 2:
            return 0
        with Fan._spi_lock:
            response = Fan._spi.xfer(SPI_COMMAND_GET_FAN_TAC[self.id])
        tac = int.from_bytes(response[-2:], 'big')
        return round(3000000.0 / tac) if tac > FAN_TAC_MIN_RAW_VALUE else 0

    def change_fan_settings(self, enable: bool, speed_percent: int) -> None:
        """Enables, disables and/or changes speed of fan

        :param enable: True to enable fan, False to disable fan
        :param speed_percent: desired fan speed as percent of maximum
        """
        fan_id = self.id
        if self.enabled and not enable:
            set_fan_vdc = SPI_COMMAND_SET_FAN_VDC[fan_id]
            set_fan_vdc[1] = FAN_VDC_MIN_RAW_VALUE
            with Fan._spi_lock:
                Fan._spi.xfer(set_fan_vdc)
                if self.speed_ctrl == 'pwm':
                    set_fan_pwm = SPI_COMMAND_SET_FAN_PWM[fan_id]
                    set_fan_pwm[1] = 0
                    Fan._spi.xfer(set_fan_pwm)
            self.speed_percent = 0
            self.enabled = False
        elif not self.enabled and enable:
            if self.speed_ctrl == 'pwm':
                set_fan_vdc = SPI_COMMAND_SET_FAN_VDC[fan_id]
                set_fan_vdc[1] = self._vdc_to_raw_value(self.vdc)
                set_fan_pwm = SPI_COMMAND_SET_FAN_PWM[fan_id]
                set_fan_pwm[1] = round(255 * speed_percent / 100)
                with Fan._spi_lock:
                    Fan._spi.xfer(set_fan_vdc)
                    Fan._spi.xfer(set_fan_pwm)
                self.speed_percent = speed_percent
            elif self.speed_ctrl == 'reduce_vdc':
                set_fan_vdc = SPI_COMMAND_SET_FAN_VDC[fan_id]
                set_fan_vdc[1] = self._vdc_to_raw_value(self.vdc * speed_percent / 100)
                with Fan._spi_lock:
                    Fan._spi.xfer(set_fan_vdc)
                self.speed_percent = speed_percent
            else:
                set_fan_vdc = SPI_COMMAND_SET_FAN_VDC[fan_id]
                set_fan_vdc[1] = self._vdc_to_raw_value(self.vdc)
                with Fan._spi_lock:
                    Fan._spi.xfer(set_fan_vdc)
                self.speed_percent = 100
            self.enabled = True
        elif self.enabled and self.speed_percent != speed_percent:
            if self.speed_ctrl == 'pwm':
                set_fan_pwm = SPI_COMMAND_SET_FAN_PWM[fan_id]
                set_fan_pwm[1] = round(255 * speed_percent / 100)
                with Fan._spi_lock:
                    Fan._spi.xfer(set_fan_pwm)
                self.speed_percent = speed_percent
            elif self.speed_ctrl == 'reduce_vdc':
                set_fan_vdc = SPI_COMMAND_SET_FAN_VDC[fan_id]
                set_fan_vdc[1] = self._vdc_to_raw_value(self.vdc * speed_percent / 100)
                with Fan._spi_lock:
                    Fan._spi.xfer(set_fan_vdc)
                self.speed_percent = speed_percent
        elif self.speed_percent == -1:
            self.speed_percent = speed_percent
