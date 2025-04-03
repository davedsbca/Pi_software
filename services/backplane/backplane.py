from __future__ import annotations
import logging
from pathlib import Path
import time
import typing

from smbus2 import SMBus, i2c_msg
import spidev
from fan_tach import Fan_tach

# constants, determined by hardware
EEPROM_SIZE_BYTES = 4096
EEPROM_PAGE_SIZE_BYTES = 32
EEPROM_PAGE_WRITE_TIME_SECS = 0.005
I2C_ADDR_CARDS_PRESENT = 0x20
I2C_ADDR_POWER_ON = 0x21
I2C_ADDR_POWER_OFF = 0x22
I2C_ADDR_SLOT_CHIP_SELECT = 0x23
I2C_ADDR_BACKPLANE_EEPROM = 0x51
I2C_ADDR_SLOT_EEPROM = 0x50
I2C_CMD_GET_INPUT = 0x00
I2C_CMD_SET_OUTPUT = 0x02
I2C_CMD_CONFIG_IO = 0x06
BACKPLANE_SSN_CHIPSELECT_BIT = 0b0001000000000000
DS2411_POWER_DELAY_SECS = 0.002
W1BUS_SCAN_TIME_SECS = 0.050
SPI_CMD_SET_DAC_OUTPUT = 0b01010000
DAC_GAIN_1X = 0b00100000
DAC_GAIN_2X = 0b00000000
SPI_CMD_READ_ADC_REG = 0x10
SPI_CMD_WRITE_ADC_REG = 0x08
ADC_REG_OSR_CFG = 0x03
ADC_REG_OPMODE_CFG = 0x04
ADC_REG_SEQUENCE_CFG = 0x10
ADC_REG_CHANNEL_SEL = 0x11
ADC_REG_AUTO_SEQ_CH_SEL = 0x12
ADC_OSR_AVG128 = 0x07
ADC_OPMODE_MAN_CONV = 0x00
ADC_OPMODE_125KSPS = 0x06
ADC_SEQ_MODE_MAN = 0x00
ADC_SEQ_MODE_AUTO = 0x01
ADC_SEQ_START = 0x10
ADC_SEQ_STOP = 0x00
FAN_TACH_GPIO = 19
FAN_PULSE_PER_REV = 2

# constants, by convention for SuperFin backplane compatibility
EEPROM_FILENAME_BLOCK_SIZE_BYTES = 100

# constants, user configurable
FAN_LEVEL_FILE = '/lco/state/fan_level'
SLOT_POWER_STATE_DIRECTORY = '/tmp/lco/state'
SLOT_POWER_STATE_FILE = SLOT_POWER_STATE_DIRECTORY + '/slot_power'
EEPROM_FILE_DIRECTORY = '/tmp/lco/eeprom'
FAN_TACH_SAMPLES_TO_AVERAGE = 100

log = logging.getLogger()


class Backplane:
    """Represents an instrument crate backplane

    Note: a Backplane object cannot be instantiated directly.  Use the
    :func:`~backplane.Backplane.get_backplane` factory method to get the appropriate backplane object
    """
    __instantiation_key = object()

    def __init__(self, key: object):
        if key != Backplane.__instantiation_key:
            raise TypeError('Backplane instantiation prohibited; use factory method get_backplane')

        self._cards_present = 0b000000000000
        self._occupied_slots = []
        self._sisns = {}
        self._names = {}
        self._sizes = {}
        self._assemblys = {}
        self._comments = {}
        self._programmed = {}
        self._auto_power_on_slots = 0b000000000000
        self._slot_power = 0b000000000000
        self._fan_volts = 5
        self._fan_level = 0.0
        self._fan_tach = None

        log.info('Initializing backplane')

        with SMBus(1) as i2c1:
            # make sure backplane has been properly initialized
            if i2c1.read_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_CONFIG_IO) != 0xf000:
                i2c1.write_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT, 0xf000)
                i2c1.write_word_data(I2C_ADDR_POWER_ON, I2C_CMD_CONFIG_IO, 0xe000)
                i2c1.write_word_data(I2C_ADDR_POWER_OFF, I2C_CMD_SET_OUTPUT, 0xf000)
                i2c1.write_word_data(I2C_ADDR_POWER_OFF, I2C_CMD_CONFIG_IO, 0xf000)
                i2c1.write_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_SET_OUTPUT, 0xffff)
                i2c1.write_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_CONFIG_IO, 0xf000)
            # Make sure no SSN devices have their chip select lines activated
            state = i2c1.read_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT) # check backplane
            if not state & BACKPLANE_SSN_CHIPSELECT_BIT: # backplane SiSN chip is activated
                i2c1.write_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT, state | BACKPLANE_SSN_CHIPSELECT_BIT) # deactivate it
                time.sleep(DS2411_POWER_DELAY_SECS) # give it time to deactivate
            state = i2c1.read_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_SET_OUTPUT) # check slots
            if state != 0xffff: # one or more slot SiSN chips are activated
                i2c1.write_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_SET_OUTPUT, 0xffff) # deactivate them
                time.sleep(DS2411_POWER_DELAY_SECS) # give them time to deactivate

        # Make sure the 1-wire bus is properly initialized and there are no active SiSN chips on it
        with open('/sys/devices/w1_bus_master1/w1_master_search', 'r') as sys_param:
            w1_master_search = int(sys_param.read())
        if w1_master_search != 0:
            with open('/sys/devices/w1_bus_master1/w1_master_search', 'w') as sys_param:
                sys_param.write('0')
        with open('/sys/devices/w1_bus_master1/w1_master_slaves', 'r') as sys_param:
            w1_master_slaves = sys_param.read()
        if not w1_master_slaves.startswith('not found.'):
            with open('/sys/devices/w1_bus_master1/w1_master_remove', 'w') as sys_param:
                for slave in w1_master_slaves.splitlines():
                    sys_param.write(slave)

        # Get the backplane SiSN
        with SMBus(1) as i2c1:
            # Activate the chip select line of the backplane SiSN chip
            state = i2c1.read_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT)
            i2c1.write_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT, state & ~BACKPLANE_SSN_CHIPSELECT_BIT)
        # Give it some time to power up
        time.sleep(DS2411_POWER_DELAY_SECS)
        # Read to SiSN
        sisn = Backplane._read_sisn()
        if sisn != 'not found':
            self._sisns[0] = sisn
        # Deactivate the chip select line of the backplane SiSN chip
        with SMBus(1) as i2c1:
            i2c1.write_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT, state)
        # Give it some time to power down
        time.sleep(DS2411_POWER_DELAY_SECS)

        # Read backplane EEPROM
        self._update_backplane_information()

        # Read the EEPROM and SiSN of all occupied slots
        self.get_occupied_slots()

        # Attempt to recover power state of slots
        Path(SLOT_POWER_STATE_DIRECTORY).mkdir(parents=True, exist_ok=True)
        try:
            with open(SLOT_POWER_STATE_FILE, 'r') as state_file:
                self._slot_power = int(state_file.readline(), 0)
        except FileNotFoundError:
            self._slot_power = 0b000000000000

        # Power on any appropriately tagged slots if necessary
        if self._slot_power & self._auto_power_on_slots != self._auto_power_on_slots:
            with SMBus(1) as i2c1:
                state = i2c1.read_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT)
                i2c1.write_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT, state | self._auto_power_on_slots)
                time.sleep(1)
                i2c1.write_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT, state)
            self._slot_power |= self._auto_power_on_slots
            with open(SLOT_POWER_STATE_FILE, 'w') as state_file:
                state_file.write(f'0x{self._slot_power:04x}\n')

        # Restore fan level
        try:
            with open(FAN_LEVEL_FILE, 'r') as state_file:
                self._fan_level = float(state_file.readline())
        except FileNotFoundError:
            self._fan_level = 1.0
        self._set_fan_level()

        # Start the fan tachometer
        self._fan_tach = Fan_tach(FAN_TACH_GPIO, FAN_PULSE_PER_REV, FAN_TACH_SAMPLES_TO_AVERAGE)

        log.info('Backplane initialized')

    @classmethod
    def get_backplane(cls) -> Backplane:
        """Retrieves the backplane object

        :return: reference to a new Backplane object
        """
        return Backplane(cls.__instantiation_key)

    @staticmethod
    def _read_eeprom(eeprom_i2c_addr: int, eeprom_owner: str) -> dict:
        """Retrieves EEPROM contents of the currently selected device

        :return: dictionary of key/value pairs found in EEPROM data
        """
        eeprom_contents = {}
        eeprom_byte_offset = i2c_msg.write(eeprom_i2c_addr, b'\x00\x00')
        read_eeprom_bytes = i2c_msg.read(eeprom_i2c_addr, 2)
        with SMBus(5) as i2c5:
            try:
                i2c5.i2c_rdwr(eeprom_byte_offset, read_eeprom_bytes)
                eeprom_data_length = int.from_bytes(read_eeprom_bytes.buf[0:2], 'big')
            except OSError as ex:
                log.error(f'{eeprom_owner} eeprom {ex.__class__.__name__}: {ex}')
                eeprom_data_length = 0
            if 0 < eeprom_data_length <= EEPROM_SIZE_BYTES:
                eeprom_byte_offset = i2c_msg.write(eeprom_i2c_addr, [0, 2 + EEPROM_FILENAME_BLOCK_SIZE_BYTES])
                read_eeprom_bytes = i2c_msg.read(eeprom_i2c_addr, eeprom_data_length)
                i2c5.i2c_rdwr(eeprom_byte_offset, read_eeprom_bytes)
        if eeprom_data_length < 1 or eeprom_data_length > EEPROM_SIZE_BYTES:
            log.warning(f'No EEPROM data found for {eeprom_owner}')
        else:
            try:
                eeprom_contents = {
                    k.lower(): v for k, v in [
                        s.split(':', 1) for s in str(bytes(read_eeprom_bytes), 'utf_8').rstrip().split('\n')
                    ]
                }
            except ValueError as ex:
                log.warning(f'{eeprom_owner} eeprom {ex.__class__.__name__}: {ex}')
        return eeprom_contents

    @staticmethod
    def _read_sisn() -> str:
        """Retrieves the SiSN of the currently selected device

        :return: silicon serial number or 'not found' if not found
        """
        # trigger a scan of the 1-wire bus
        with open('/sys/devices/w1_bus_master1/w1_master_search', 'w') as sys_param:
            sys_param.write('1')
        # Give it some time to scan
        time.sleep(W1BUS_SCAN_TIME_SECS)
        # Get the result
        with open('/sys/devices/w1_bus_master1/w1_master_slaves', 'r') as sys_param:
            w1_master_slaves = sys_param.read().rstrip('\t\n\r .')
        # Process the result
        if w1_master_slaves == 'not found':
            return 'not found'
        # remove the found SiSN device from the bus
        with open('/sys/devices/w1_bus_master1/w1_master_remove', 'w') as sys_param:
            sys_param.write(w1_master_slaves)
        # trim off the family ID and save the SiSN
        return w1_master_slaves[3:]

    def _update_backplane_information(self) -> None:
        """Reads and caches SiSN and EEPROM data for the backplane
        """
        eeprom_contents = Backplane._read_eeprom(I2C_ADDR_BACKPLANE_EEPROM, 'Backplane')
        for k, v in eeprom_contents.items():
            if k.startswith('desc'):
                self._names[0] = v
            elif k == 'size':
                self._sizes[0] = v
            elif k.startswith('assembly'):
                self._assemblys[0] = v
            elif k.startswith('comment'):
                self._comments[0] = v
            elif k.startswith('date') and 'program' in k:
                self._programmed[0] = v
            elif k.startswith('fan') and 'volts' in k:
                self._fan_volts = 10 if int(float(v)) > 5 else 5

    def _update_slot_information(self, slot: int) -> None:
        """Reads and caches SiSN and EEPROM data for the specified slot
        """
        # Activate the chip select line of the slot
        with SMBus(1) as i2c1:
            i2c1.write_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_SET_OUTPUT, 0xffff & ~(1 << (slot - 1)))
        # Give the SiSN chip some time to power up
        time.sleep(DS2411_POWER_DELAY_SECS)
        # Read slot EEPROM
        eeprom_contents = Backplane._read_eeprom(I2C_ADDR_SLOT_EEPROM, f'Slot {slot}')
        for k, v in eeprom_contents.items():
            if k.startswith('desc'):
                self._names[slot] = v
            elif k == 'size':
                self._sizes[slot] = v
            elif k.startswith('assembly'):
                self._assemblys[slot] = v
            elif k.startswith('comment'):
                self._comments[slot] = v
            elif k.startswith('date') and 'program' in k:
                self._programmed[slot] = v
            elif k.startswith('auto') and 'on' in k:
                if v.lower() in ('t', 'true', 'y', 'yes', 'on', '1'):
                    self._auto_power_on_slots |= (1 << (slot - 1))
        # Get the slot SiSN
        sisn = Backplane._read_sisn()
        if sisn != 'not found':
            self._sisns[slot] = sisn
        # Deactivate the chip select line of the slot SiSN chip
        with SMBus(1) as i2c1:
            i2c1.write_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_SET_OUTPUT, 0xffff)
        # Give it some time to power down
        time.sleep(DS2411_POWER_DELAY_SECS)

    def _remove_slot_information(self, slot: int) -> None:
        """Deletes any previusly retrieved information about the specified slot
        """
        if slot in self._sisns:
            del self._sisns[slot]
        if slot in self._names:
            del self._names[slot]
        if slot in self._sizes:
            del self._sizes[slot]
        if slot in self._assemblys:
            del self._assemblys[slot]
        if slot in self._comments:
            del self._comments[slot]
        if slot in self._programmed:
            del self._programmed[slot]
        self._auto_power_on_slots &= ~(1 << (slot - 1))

    def _save_slot_power_state(self) -> None:
        """Saves current value of _slot_power parameter to a file
        """
        try:
            with open(SLOT_POWER_STATE_FILE, 'r') as state_file:
                state = int(state_file.readline(), 0)
        except FileNotFoundError:
            state = None
        if state != self._slot_power:
            with open(SLOT_POWER_STATE_FILE, 'w') as state_file:
                state_file.write(f'0x{self._slot_power:04x}\n')

    def _set_fan_level(self) -> None:
        """Adjusts output voltage of DAC controlling fan speed based on current value
           of _fan_level parameter
        """
        dac = spidev.SpiDev()
        dac.open(0, 2)
        dac.max_speed_hz = 10000000
        gain = DAC_GAIN_1X if self._fan_volts == 5 else DAC_GAIN_2X
        output = round(4096.0 * self._fan_level)
        if output > 4095:
            output = 4095
        dac.xfer([SPI_CMD_SET_DAC_OUTPUT | gain | output >> 8, output & 0xff])
        dac.close()

    def _save_fan_level(self) -> None:
        """Saves current value of _fan_level parameter to a file
        """
        try:
            with open(FAN_LEVEL_FILE, 'r') as state_file:
                fan_level = float(state_file.readline())
        except FileNotFoundError:
            fan_level = None
        if fan_level != self._fan_level:
            with open(FAN_LEVEL_FILE, 'w') as state_file:
                state_file.write(f'{self._fan_level:0.3f}\n')

    def get_occupied_slots(self) -> typing.List[int]:
        """Returns list of occupied slots updating slot information if any modules
           have been added of removed

        :return: list of occupied slots
        """
        with SMBus(1) as i2c1:
            cards_present = i2c1.read_word_data(I2C_ADDR_CARDS_PRESENT, I2C_CMD_GET_INPUT) ^ 0xffff
        if cards_present == self._cards_present:
            return self._occupied_slots
        occupied_slots = []
        slot = 1
        while cards_present:
            if cards_present & 1:
                occupied_slots.append(slot)
            slot += 1
            cards_present >>= 1
        slot_set = set(occupied_slots)
        for emptied_slot in [slot for slot in self._occupied_slots if slot not in slot_set]:
            self._remove_slot_information(emptied_slot)
        slot_set = set(self._occupied_slots)
        for populated_slot in [slot for slot in occupied_slots if slot not in slot_set]:
            self._update_slot_information(populated_slot)
        self._cards_present = cards_present
        self._occupied_slots = occupied_slots
        return occupied_slots

    def get_name(self, slot: typing.Optional[int] = None) -> str:
        """Returns name of backplane or module in designated slot

        :param slot (optional): slot number
        :return: name of backplane or module in designated slot
        """
        if slot is None:
            return self._names.get(0, 'Unknown Instrument Crate')
        return self._names.get(slot, 'N/A')

    def get_size(self, slot: typing.Optional[int] = None) -> str:
        """Returns size of backplane or module in designated slot

        :param slot (optional): slot number
        :return: size of backplane or module in designated slot
        """
        if slot is None:
            slot = 0
        return self._sizes.get(slot, 'unknown')

    def get_sisn(self, slot: typing.Optional[int] = None) -> str:
        """Returns silicon serial number of backplane or module in designated slot

        :param slot (optional): slot number
        :return: SiSN of backplane or module in designated slot
        """
        if slot is None:
            slot = 0
        sisn = self._sisns.get(slot, 'not found')
        if len(sisn) != 12: # try reading the SiSN again
            with SMBus(1) as i2c1:
                if slot == 0:
                    # Activate the chip select line of the backplane SiSN chip
                    state = i2c1.read_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT)
                    i2c1.write_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT, state & ~BACKPLANE_SSN_CHIPSELECT_BIT)
                else:
                    # Activate the chip select line of the slot
                    i2c1.write_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_SET_OUTPUT, 0xffff & ~(1 << (slot - 1)))
            # Give the SiSN chip some time to power up
            time.sleep(DS2411_POWER_DELAY_SECS)
            # Get the SiSN
            sisn = Backplane._read_sisn()
            with SMBus(1) as i2c1:
                if slot == 0:
                    # Deactivate the chip select line of the backplane SiSN chip
                    i2c1.write_word_data(I2C_ADDR_POWER_ON, I2C_CMD_SET_OUTPUT, state)
                else:
                    # Deactivate the chip select line of the slot SiSN chip
                    i2c1.write_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_SET_OUTPUT, 0xffff)
            # Give it some time to power down
            time.sleep(DS2411_POWER_DELAY_SECS)
            if sisn != 'not found':
                self._sisns[slot] = sisn
        return sisn

    def get_info(self, slot: typing.Optional[int] = None) -> typing.Tuple[str, str, str]:
        """Returns module assembly number, date programmed and comment for backplane or
           designated slot, if any

        :param slot (optional): slot number
        :return: assembly number, date programmed and comment, if any
        """
        if slot is None:
            slot = 0
        return self._assemblys.get(slot, ''), self._programmed.get(slot, ''), self._comments.get(slot, '')

    def get_power_current(self, slot: int) -> typing.Tuple[bool, float]:
        """Returns power state and current draw of designated slot

        :param slot: slot number
        :return: True if slot is powered on, otherwise False, and current draw of slot in amps
        """
        power = self._slot_power & (1 << (slot - 1)) != 0
        adc = spidev.SpiDev()
        adc.open(0, (slot - 1) // 8)
        adc.max_speed_hz = 10000000
        adc.xfer([SPI_CMD_WRITE_ADC_REG, ADC_REG_SEQUENCE_CFG, ADC_SEQ_MODE_MAN])
        adc.xfer([SPI_CMD_WRITE_ADC_REG, ADC_REG_OPMODE_CFG, ADC_OPMODE_MAN_CONV | ADC_OPMODE_125KSPS])
        adc.xfer([SPI_CMD_WRITE_ADC_REG, ADC_REG_OSR_CFG, ADC_OSR_AVG128])
        adc.xfer([SPI_CMD_WRITE_ADC_REG, ADC_REG_CHANNEL_SEL, (slot - 1) % 8])
        time.sleep(0.001)
        adc.xfer([0x00, 0x00, 0x00])
        time.sleep(0.001)
        response = adc.xfer([0x00, 0x00, 0x00])
        adc.close()
        value = int.from_bytes(response[0:2], byteorder = 'big')
        current = (6.25 * value) / 0xffff
        return power, current

    def get_slot_power(self, slot: int) -> bool:
        """Returns power state of designated slot

        :param slot: slot number
        :return: True if slot is powered on, otherwise False
        """
        return self._slot_power & (1 << (slot - 1)) != 0

    def set_slot_power(self, slot: int, power: bool) -> None:
        """Sets the power state of the designated slot

        :param slot: slot number
        :param power: True to power on designated slot, False to power it off
        """
        occupied_slot_before = slot in self._occupied_slots
        occupies_slot_now = slot in self.get_occupied_slots()
        slot_power_i2c_addr = I2C_ADDR_POWER_ON if power else I2C_ADDR_POWER_OFF
        slot_power_bit = 1 << (slot - 1)
        with SMBus(1) as i2c1:
            state = i2c1.read_word_data(slot_power_i2c_addr, I2C_CMD_SET_OUTPUT)
            i2c1.write_word_data(slot_power_i2c_addr, I2C_CMD_SET_OUTPUT, state | slot_power_bit)
            time.sleep(1)
            i2c1.write_word_data(slot_power_i2c_addr, I2C_CMD_SET_OUTPUT, state)
        if power:
            if occupied_slot_before and occupies_slot_now:
                self._update_slot_information(slot)
            self._slot_power |= slot_power_bit
        else:
            self._slot_power &= ~slot_power_bit
        self._save_slot_power_state()

    def get_temperatures(self) -> typing.Tuple[float, float]:
        """Return air inlet and outlet temperatures of instrument crate

        :return: inlet and outlet temperatures in degrees Celcius
        """
        adc = spidev.SpiDev()
        adc.open(0, 1)
        adc.max_speed_hz = 10000000
        adc.xfer([SPI_CMD_WRITE_ADC_REG, ADC_REG_SEQUENCE_CFG, ADC_SEQ_MODE_MAN])
        adc.xfer([SPI_CMD_WRITE_ADC_REG, ADC_REG_OPMODE_CFG, ADC_OPMODE_MAN_CONV | ADC_OPMODE_125KSPS])
        adc.xfer([SPI_CMD_WRITE_ADC_REG, ADC_REG_OSR_CFG, ADC_OSR_AVG128])
        adc.xfer([SPI_CMD_WRITE_ADC_REG, ADC_REG_CHANNEL_SEL, 0x4])
        time.sleep(0.001)
        adc.xfer([SPI_CMD_WRITE_ADC_REG, ADC_REG_CHANNEL_SEL, 0x5])
        time.sleep(0.001)
        response = adc.xfer([0x00, 0x00, 0x00])
        value = int.from_bytes(response[0:2], byteorder = 'big')
        inlet = (500.0 * value) / 0xffff - 273.15
        time.sleep(0.001)
        response = adc.xfer([0x00, 0x00, 0x00])
        adc.close()
        value = int.from_bytes(response[0:2], byteorder = 'big')
        outlet = (500.0 * value) / 0xffff - 273.15
        return inlet, outlet

    def get_fan_volts(self) -> int:
        """Return maximum voltage used for fan speed control

        :return: maximum voltage used for fan speed control
        """
        return self._fan_volts
    
    def get_fan_rpm(self) -> int:
        """Return fan speed

        :return: fan speed in revolutions per minute
        """
        rpm = self._fan_tach.get_rpm()
        self._fan_tach.reset()
        return rpm

    def get_legacy_fan_stats(self) -> typing.Tuple[float, bool]:
        """Return current fan level setting and if the fan is currently running

        :return:  fan level setting in range 0.0 - 1.0 and True if fan speed != 0, otherwise False
        """
        running  = self._fan_tach.get_rpm() != 0
        self._fan_tach.reset()
        return self._fan_level, running

    def get_fan_level(self) -> float:
        """Return current fan level setting

        :return:  fan level setting in range 0.0 - 1.0
        """
        return self._fan_level

    def set_fan_level(self, fan_level: float) -> None:
        """Sets the fan level

        :param fan_level: fan level setting in range 0.0 - 1.0
        """
        self._fan_level = fan_level
        self._set_fan_level()
        self._save_fan_level()

    def retrieve_eeprom_file(self, slot: typing.Optional[int] = None) -> typing.Tuple[str, bytes]:
        """Retrieves file name and contents of the file stored in the EEPROM of the backplane or specified slot

        :param slot (optional): slot number
        :return: filename and file contents, if any
        """
        filename = ''
        if slot is None:
            eeprom_i2c_addr = I2C_ADDR_BACKPLANE_EEPROM
            eeprom_owner = 'Backplane'
        else:
            eeprom_i2c_addr = I2C_ADDR_SLOT_EEPROM
            eeprom_owner = f'Slot {slot}'
            # Activate the chip select line of the slot EEPROM
            with SMBus(1) as i2c1:
                i2c1.write_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_SET_OUTPUT, 0xffff & ~(1 << (slot - 1)))
        eeprom_byte_offset = i2c_msg.write(eeprom_i2c_addr, b'\x00\x00')
        read_eeprom_bytes = i2c_msg.read(eeprom_i2c_addr, 2 + EEPROM_FILENAME_BLOCK_SIZE_BYTES)
        with SMBus(5) as i2c5:
            try:
                i2c5.i2c_rdwr(eeprom_byte_offset, read_eeprom_bytes)
                eeprom_data_length = int.from_bytes(read_eeprom_bytes.buf[0:2], 'big')
            except OSError as ex:
                log.error(f'{eeprom_owner} eeprom {ex.__class__.__name__}: {ex}')
                eeprom_data_length = 0
            if 0 < eeprom_data_length <= EEPROM_SIZE_BYTES:
                filename = str(
                    read_eeprom_bytes.buf[2:read_eeprom_bytes.buf[2:2 + EEPROM_FILENAME_BLOCK_SIZE_BYTES].index(0) + 2], 'ascii'
                )
                eeprom_byte_offset = i2c_msg.write(eeprom_i2c_addr, [0, 2 + EEPROM_FILENAME_BLOCK_SIZE_BYTES])
                read_eeprom_bytes = i2c_msg.read(eeprom_i2c_addr, eeprom_data_length)
                i2c5.i2c_rdwr(eeprom_byte_offset, read_eeprom_bytes)
        if slot:
            # Deactivate the chip select line of the slot EEPROM
            with SMBus(1) as i2c1:
                i2c1.write_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_SET_OUTPUT, 0xffff)
        return filename, bytes(read_eeprom_bytes) if filename else bytes(0)

    def store_eeprom_file(self, filename: str, contents: bytes, slot: typing.Optional[int] = None) -> None:
        """Stores the specified file name and contents of the file into the EEPROM of the backplane or specified slot

        :param slot (optional): slot number
        """
        filename_length = len(filename)
        file_size = len(contents)
        byte_count = 2 + EEPROM_FILENAME_BLOCK_SIZE_BYTES + file_size
        last_page_bytes_used = byte_count % EEPROM_PAGE_SIZE_BYTES
        if last_page_bytes_used:
            byte_count += EEPROM_PAGE_SIZE_BYTES - last_page_bytes_used
        rawbytes = bytearray(byte_count)
        rawbytes[0] = file_size >> 8
        rawbytes[1] = file_size & 0xff
        rawbytes[2:filename_length + 2] = filename.encode()
        rawbytes[2 + EEPROM_FILENAME_BLOCK_SIZE_BYTES:2 + EEPROM_FILENAME_BLOCK_SIZE_BYTES + file_size] = contents
        if slot is None:
            eeprom_i2c_addr = I2C_ADDR_BACKPLANE_EEPROM
            eeprom_owner = 'Backplane'
        else:
            eeprom_i2c_addr = I2C_ADDR_SLOT_EEPROM
            eeprom_owner = f'Slot {slot}'
            # Activate the chip select line of the slot EEPROM
            with SMBus(1) as i2c1:
                i2c1.write_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_SET_OUTPUT, 0xffff & ~(1 << (slot - 1)))
        page_offset = 0
        offset_bytes = bytearray(2)
        with SMBus(5) as i2c5:
            try:
                while page_offset < byte_count:
                    offset_bytes[0] = page_offset >> 8
                    offset_bytes[1] = page_offset & 0xff
                    bytes_to_write = offset_bytes + rawbytes[page_offset:page_offset + EEPROM_PAGE_SIZE_BYTES]
                    i2c5.i2c_rdwr(i2c_msg.write(eeprom_i2c_addr, bytes_to_write))
                    time.sleep(EEPROM_PAGE_WRITE_TIME_SECS)
                    page_offset += EEPROM_PAGE_SIZE_BYTES
            except OSError as ex:
                log.error(f'{eeprom_owner} eeprom {ex.__class__.__name__}: {ex}')
        if slot:
            # Deactivate the chip select line of the slot EEPROM
            with SMBus(1) as i2c1:
                i2c1.write_word_data(I2C_ADDR_SLOT_CHIP_SELECT, I2C_CMD_SET_OUTPUT, 0xffff)
            self._remove_slot_information(slot)
            self._update_slot_information(slot)
        else:
            if 0 in self._names:
                del self._names[0]
            if 0 in self._sizes:
                del self._sizes[0]
            if 0 in self._assemblys:
                del self._assemblys[0]
            if 0 in self._comments:
                del self._comments[0]
            if 0 in self._programmed:
                del self._programmed[0]
            self._update_backplane_information()
