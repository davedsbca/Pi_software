import time

SHUTTER_MAX_EXPOSURE_SECS = 12.0 * 60.0 * 60.0
EXPOSING_COUNT = 3
MOVING_COUNT = 3

class Shutter:

    def __init__(self):
        self._exposing = 0
        self._homing = 0
        self._moving = 0
        self._position = 0.0
        self._duration = 0.0
        self._light = False
        self._utstart = 0.0
        self._utstop = 0.0
        self._clock_error = 0.0

    @classmethod
    def get_shutter(cls, pmd):
        return Shutter()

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

    def get_exposing(self):
        if self._exposing == EXPOSING_COUNT:
            self._position = -112.1
            self._utstart = time.time()
        if self._exposing:
            self._exposing -= 1
            return True
        self._position = 0.0
        self._utstop = self._utstart + self._duration
        self._clock_error = 0.000123
        return False

    def get_status(self):
        return self._exposing != 0, self._homing != 0, self._moving != 0, self._position == -112.1, self._position

    def get_config(self):
        return 0.0, -112.1, 0.0, -224.2

    def get_exposure(self):
        return self._duration, self._light, self._utstart, self._utstop, self._clock_error

    def home(self):
        if self._exposing:
            return False, 'exposure in progress'
        if self._homing or self._moving:
            return False, 'shutter is currently in motion'
        self._homing = MOVING_COUNT
        self._position = 0.0
        return True, ''

    def stop(self):
        if self._exposing:
            return False
        self._homing = 0
        self._moving = 0
        return True

    def change_position(self, position):
        if self._exposing:
            return False, 'exposure in progress'
        if self._homing or self._moving:
            return False, 'shutter is currently in motion'
        if self._position != position:
            self._moving = MOVING_COUNT
            self._position = position
        return True, ''

    def expose(self, duration, light):
        if self._exposing:
            return False, 'exposure in progress'
        if self._homing or self._moving:
            return False, 'shutter is currently in motion'
        self._exposing = EXPOSING_COUNT
        self._duration = duration
        self._light = light
        self._utstop = self._utstart = 0.0
        return True, ''

    def stop_exposure(self):
        self._exposing = 0
