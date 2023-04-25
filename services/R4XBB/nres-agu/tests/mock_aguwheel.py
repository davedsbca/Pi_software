MOVING_COUNT = 3


class AGUWheel:
    _wheel = None

    def __init__(self):
        self.wheel_positions = 5
        self._moving = 0
        self._position = 0

    @classmethod
    def get_wheel(cls, pmd, fpga):
        cls._wheel = AGUWheel()
        return cls._wheel

    def get_position(self):
        if self._moving:
            self._moving -= 1
            return 808
        return self._position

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
