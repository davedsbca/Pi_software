import typing

class Backplane:

    def __init__(self):
        self._occupied_slots = [3, 5, 7, 9, 11]
        self._slot_power = [False] * 12
        for slot in self._occupied_slots:
            self._slot_power[slot - 1] = True
        self._fan_level = 1.0

    @classmethod
    def get_backplane(cls):
        return Backplane()

    def get_occupied_slots(self):
        return self._occupied_slots

    def get_name(self, slot: typing.Optional[int] = None):
        if slot is None:
            return 'Long Instrument Crate'
        elif slot == 3:
            return 'OxFocus Mechanism Controller'
        elif slot == 5:
            return 'M1 Cell Controller'
        elif slot == 7:
            return 'USB Fiber Extender Module'
        elif slot == 9:
            return 'NRES-AGU Mechanism Controller'
        elif slot == 11:
            return 'Archon PSM'
        else:
            return 'N/A'

    def get_size(self, slot: typing.Optional[int] = None):
        if slot is None:
            return '2x6L'
        elif slot in [3, 5, 7, 9]:
            return '2L'
        elif slot == 11:
            return '1L'
        else:
            return 'unknown'

    def get_sisn(self, slot: typing.Optional[int] = None):
        if slot is None:
            return '0000a1b2c3d4'
        elif slot == 3:
            return '000033333333'
        elif slot == 5:
            return '000055555555'
        elif slot == 7:
            return '000077777777'
        elif slot == 9:
            return '000099999999'
        elif slot == 11:
            return '0000bbbbbbbb'
        else:
            return 'not found'

    def get_info(self, slot: typing.Optional[int] = None):
        if slot is None:
            return '810-00039', ''
        elif slot == 3:
            return '810-00021r1', ''
        elif slot == 5:
            return '810-00021r1', ''
        elif slot == 7:
            return '810-00095', ''
        elif slot == 9:
            return '810-00100', ''
        elif slot == 11:
            return '810-00097', ''
        else:
            return '', ''

    def get_power_current(self, slot: int):
        power = self._slot_power[slot - 1]
        if slot == 3:
            current = 0.075
        elif slot == 5:
            current = 0.9
        elif slot == 7:
            current = 0.105
        elif slot == 9:
            current = 0.2
        elif slot == 11:
            current = 0.044
        else:
            current = 0.006
        return power, current

    def get_slot_power(self, slot: int):
        return self._slot_power[slot - 1]

    def set_slot_power(self, slot: int, power: bool):
        self._slot_power[slot - 1] = power

    def get_temperatures(self):
        return 23.3, 25.5

    def get_fan_volts(self):
        return 5
    
    def get_fan_rpm(self):
        return round(3500 * self._fan_level)

    def get_legacy_fan_stats(self):
        return self._fan_level, self._fan_level != 0.0

    def get_fan_level(self):
        return self._fan_level

    def set_fan_level(self, fan_level: float):
        self._fan_level = fan_level
