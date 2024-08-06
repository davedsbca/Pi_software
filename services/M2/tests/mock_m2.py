M2_TILT_LIMIT = 14240.0
POLE_LENGTH_MM = 9.0
POLE_STEPS_PER_MM = 251.9526
POLE_LIMIT = round(POLE_LENGTH_MM / 2 * POLE_STEPS_PER_MM)
MOVING_COUNT = 3


class PoleStats:
    __slots__ = 'position', 'negative_limit', 'positive_limit'
    def __init__(self, position: float, negative_limit: bool, positive_limit: bool):
        self.position = position
        self.negative_limit = negative_limit
        self.positive_limit = positive_limit


class LegacyStats:
    __slots__ = 'focus', 'pitch', 'roll', 'pole', 'pole_left', 'pole_right', 'moving'
    def __init__(
            self, focus: float, pitch: float, roll: float,
            pole: PoleStats, pole_left: PoleStats, pole_right: PoleStats, moving: bool
        ):
        self.focus = focus
        self.pitch = pitch
        self.roll = roll
        self.pole = pole
        self.pole_left = pole_left
        self.pole_right = pole_right
        self.moving = moving


class M2:

    def __init__(self):
        self._pole = 0
        self._pole_left = 0
        self._pole_right = 0
        self._moving = 0
        self._homed = False
        self._fan_level = 1.0

    @classmethod
    def get_m2(cls, pmd, fpga):
        return M2()

    def get_software_limits(self):
        return -4.5, 4.5, 14240.0

    def get_focus(self):
        return (self._pole + self._pole_left + self._pole_right) / (3 * POLE_STEPS_PER_MM)

    def get_pitch(self):
        return 9.40989 * (self._pole - 0.5 * self._pole_left - 0.5 * self._pole_right)

    def get_roll(self):
        return 8.14922 * (self._pole_left - self._pole_right)

    def get_position(self):
        focus = (self._pole + self._pole_left + self._pole_right) / (3 * POLE_STEPS_PER_MM)
        pitch = 9.40989 * (self._pole - 0.5 * self._pole_left - 0.5 * self._pole_right)
        roll = 8.14922 * (self._pole_left - self._pole_right)
        at_negative_limit = self._pole <= -POLE_LIMIT or self._pole_left <= -POLE_LIMIT or self._pole_right <= -POLE_LIMIT
        at_positive_limit = self._pole >= POLE_LIMIT or self._pole_left >= POLE_LIMIT or self._pole_right >= POLE_LIMIT
        return focus, pitch, roll, at_negative_limit, at_positive_limit

    def get_moving(self):
        if self._moving:
            self._moving -= 1
            return True
        return False

    def get_homed(self):
        if self._moving:
            self._moving -= 1
            return True
        return self._homed

    def get_pole_status(self):
        return (
            self._pole, self._pole <= -POLE_LIMIT, self._pole >= POLE_LIMIT,
            self._pole_left, self._pole_left <= -POLE_LIMIT, self._pole_left >= POLE_LIMIT,
            self._pole_right, self._pole_right <= -POLE_LIMIT, self._pole_right >= POLE_LIMIT
        )

    def get_m2_status(self):
        focus = (self._pole + self._pole_left + self._pole_right) / (3 * POLE_STEPS_PER_MM)
        pitch = 9.40989 * (self._pole - 0.5 * self._pole_left - 0.5 * self._pole_right)
        roll = 8.14922 * (self._pole_left - self._pole_right)
        pole = PoleStats(self._pole / POLE_STEPS_PER_MM, self._pole <= -POLE_LIMIT, self._pole >= POLE_LIMIT)
        pole_left = PoleStats(self._pole_left / POLE_STEPS_PER_MM, self._pole_left <= -POLE_LIMIT, self._pole_left >= POLE_LIMIT)
        pole_right = PoleStats(self._pole_right / POLE_STEPS_PER_MM, self._pole_right <= -POLE_LIMIT, self._pole_right >= POLE_LIMIT)
        return LegacyStats(focus, pitch, roll, pole, pole_left, pole_right, self._moving > 0)

    def get_config(self):
        return {'m2': {
                    'fan_volts': 5,
                    'pole': {
                        'motor_drive_current': 1.0,
                        'motor_hold_current': 0.0,
                        'mechanical_zero_offset': 0.0
                    },
                    'pole_left': {
                        'motor_drive_current': 1.0,
                        'motor_hold_current': 0.0,
                        'mechanical_zero_offset': 0.0
                    },
                    'pole_right': {
                        'motor_drive_current': 1.0,
                        'motor_hold_current': 0.0,
                        'mechanical_zero_offset': 0.0
                    },
                    'software_limits': {
                        'negative_limit': -4.5,
                        'positive_limit': 4.5,
                        'maximum_tilt': 14240.0
               } } }

    def home(self):
        if self._moving:
            return False
        self._moving = MOVING_COUNT
        self._focus = 0.0
        self._pitch = 0.0
        self._roll = 0.0
        self._homed = True
        return True

    def change_focus(self, position):
        if self._moving:
            return False, 'M2 stage is currently in motion'
        delta = round((position - self.get_focus()) * POLE_STEPS_PER_MM)
        if delta == 0:
            return True, ''
        at_negative_limit = self._pole <= -POLE_LIMIT or self._pole_left <= -POLE_LIMIT or self._pole_right <= -POLE_LIMIT
        at_positive_limit = self._pole >= POLE_LIMIT or self._pole_left >= POLE_LIMIT or self._pole_right >= POLE_LIMIT
        if at_negative_limit and delta < 0:
            return False, 'attempt to move into negative limit'
        if at_positive_limit and delta > 0:
            return False, 'attempt to move into positive limit'
        self._moving = MOVING_COUNT
        self._pole += delta
        self._pole_left += delta
        self._pole_right += delta
        return True, ''

    def change_pitch(self, arcsecs):
        if self._moving:
            return False, 'M2 stage is currently in motion'
        pitch = 9.40989 * (self._pole - 0.5 * self._pole_left - 0.5 * self._pole_right)
        pitch_delta = arcsecs - pitch
        delta = round(0.07085 * pitch_delta)
        deltaL = deltaR = round(-0.03542 * pitch_delta)
        if self._pole <= -POLE_LIMIT and delta < 0:
            return False, 'attempt to move into negative limit'
        if self._pole >= POLE_LIMIT and delta > 0:
            return False, 'attempt to move into positive limit'
        if self._pole_left <= -POLE_LIMIT and deltaL < 0:
            return False, 'attempt to move into negative limit'
        if self._pole_left >= POLE_LIMIT and deltaL > 0:
            return False, 'attempt to move into positive limit'
        if self._pole_right <= -POLE_LIMIT and deltaR < 0:
            return False, 'attempt to move into negative limit'
        if self._pole_right >= POLE_LIMIT and deltaR > 0:
            return False, 'attempt to move into positive limit'
        self._moving = MOVING_COUNT
        self._pole += delta
        self._pole_left += deltaL
        self._pole_right += deltaR
        return True, ''

    def change_roll(self, arcsecs):
        if self._moving:
            return False, 'M2 stage is currently in motion'
        roll = 8.14922 * (self._pole_left - self._pole_right)
        roll_delta = arcsecs - roll
        deltaL = round(0.06136 * roll_delta)
        deltaW = round(-0.06136 * roll_delta)
        if self._pole_left <= -POLE_LIMIT and deltaL < 0:
            return False, 'attempt to move into negative limit'
        if self._pole_left >= POLE_LIMIT and deltaL > 0:
            return False, 'attempt to move into positive limit'
        if self._pole_right <= -POLE_LIMIT and deltaW < 0:
            return False, 'attempt to move into negative limit'
        if self._pole_right >= POLE_LIMIT and deltaW > 0:
            return False, 'attempt to move into positive limit'
        self._moving = MOVING_COUNT
        self._pole_left += deltaL
        self._pole_right += deltaW
        return True, ''

    def stop(self):
        self._moving = 0

    def get_temperatures(self):
        return 21.0, 22.0, 23.0, 24.0, 25.0, 26.0

    def get_fan_level(self):
        return self._fan_level
    
    def set_fan_level(self, fan_level):
        self._fan_level = fan_level

    def get_fan_rpm(self):
        return round(3600 * self._fan_level)