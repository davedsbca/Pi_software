FOCUS_STAGE_LENGTH_MM = 50.0
MOVING_COUNT = 3

class Focus:

    def __init__(self):
        self._position = 0.0
        self._homing = 0
        self._moving = 0
        self._at_negative_limit = False
        self._at_positive_limit = False

    @classmethod
    def get_focus(cls, pmd):
        return Focus()

    def get_position(self):
        return self._position

    def get_homing(self):
        if self._homing:
            self._homing -= 1
            return True
        return False

    def get_moving(self):
        if self._moving:
            self._moving -= 1
            return True
        return False

    def get_status(self):
        return self._position, self._homing != 0, self._moving != 0, self._at_negative_limit, self._at_positive_limit

    def get_config(self):
        return 0.0, False

    def home(self):
        if self._homing:
            return False
        self._homing = MOVING_COUNT
        self._position = 0.0
        return True

    def stop(self):
        self._homing = 0
        self._moving = 0

    def change_position(self, position):
        if self._moving:
            return False, 'focus stage is currently in motion'
        if self._position != position:
            self._moving = MOVING_COUNT
            self._position = position
        return True, ''
