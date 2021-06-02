
class Heater:
    _heater = None

    def __init__(self):
        self.power_percent = 0

    @classmethod
    def get_heater(cls, spi, spi_lock):
        _heater = Heater()
        return _heater
