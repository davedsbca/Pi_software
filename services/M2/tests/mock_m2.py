POLE_LENGTH_MM = 9.0
MOVING_COUNT = 3

class M2:

    def __init__(self):
        self._focus = 0.0
        self._pitch = 0.0
        self._roll = 0.0
        self._moving = 0
        self._at_negative_limit = False
        self._at_positive_limit = False

    @classmethod
    def get_m2(cls, pmd, fpga):
        return M2()

    def get_focus(self):
        return self._focus

    def get_homing(self):
        if self._moving:
            self._moving -= 1
            return True
        return False

    def get_moving(self):
        if self._moving:
            self._moving -= 1
            return True
        return False

    def get_status(self):
        return self._focus, self._pitch, self._roll, self._moving != 0, self._at_negative_limit, self._at_positive_limit

    def get_config(self):
        return 0.0, False

    def home(self):
        if self._moving:
            return False
        self._moving = MOVING_COUNT
        self._focus = 0.0
        self._pitch = 0.0
        self._roll = 0.0
        return True

    def stop(self):
        self._moving = 0

    def change_focus(self, position):
        if self._moving:
            return False, 'M2 stage is currently in motion'
        if self._focus != position:
            self._moving = MOVING_COUNT
            self._focus = position
        return True, ''

    def change_pitch(self, position):
        if self._moving:
            return False, 'M2 stage is currently in motion'
        if self._pitch != position:
            self._moving = MOVING_COUNT
            self._pitch = position
        return True, ''

    def change_rolls(self, position):
        if self._moving:
            return False, 'M2 stage is currently in motion'
        if self._roll != position:
            self._moving = MOVING_COUNT
            self._roll = position
        return True, ''
