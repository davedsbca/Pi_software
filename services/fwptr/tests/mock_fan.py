MAX_RPM = 3000


class Fan:
    _fans = None

    def __init__(self, fan_id, pins, vdc, speed_ctrl, enabled, speed_percent):
        self.id = fan_id
        self.pins = pins
        self.vdc = vdc
        self.speed_ctrl = speed_ctrl
        self.enabled = enabled
        self.speed_percent = speed_percent

    @classmethod
    def get_fans(cls, spi, spi_lock):
        cls._fans = [Fan(0, 4, 12.0, 'pwm', True, 100), Fan(1, 3, 5.0, 'reduce_vdc', False, 0)]
        return cls._fans

    @classmethod
    def save_configuration(cls):
        pass

    def get_rpm(self):
        return MAX_RPM * self.speed_percent // 100

    def change_fan_settings(self, enable: bool, speed_percent: int):
        if enable and not self.enabled:
            self.enabled = True
            self.speed_percent = 100 if self.speed_ctrl == 'none' else speed_percent
        elif not enable and self.enabled:
            self.enabled = False
            self.speed_percent = 0
        elif self.enabled and speed_percent != self.speed_percent:
            if self.speed_ctrl != 'none':
                self.speed_percent = speed_percent
