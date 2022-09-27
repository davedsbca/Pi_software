MOVING_COUNT = 3


class Filterwheel:
    _filterwheels = None

    def __init__(self, positions, temperature, humidity):
        self.filter_positions = positions
        self._moving = 0
        self._position = 0
        self._temperature = temperature
        self._humidity = humidity

    @classmethod
    def get_filterwheels(cls, pmd, fpga):
        cls._filterwheels = [Filterwheel(10, 22.5, 49.8)]
        return cls._filterwheels

    def get_position(self):
        if self._moving:
            self._moving -= 1
            return 808
        return self._position

    def get_environment(self):
        return self._temperature, self._humidity

    def get_status(self):
        if self._moving:
            self._moving -= 1
            return 808, self._temperature, self._humidity
        return self._position, self._temperature, self._humidity

    def home(self):
        if self._moving:
            return False
        self._moving = MOVING_COUNT
        self._position = 0
        return True

    def stop(self):
        self._moving = 0
        self._position = -1

    def change_position(self, position):
        if self._moving:
            return False
        if self._position != position:
            self._moving = MOVING_COUNT
            self._position = position
        return True
