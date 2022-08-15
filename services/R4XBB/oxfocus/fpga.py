from spidev import SpiDev
import threading


class FPGAInterface:
    def __init__(self):
        spibus = SpiDev()
        spibus.open(0, 1)
        spibus.max_speed_hz = 8333333
        self._spibus = spibus
        self.xfer = spibus.xfer
        self.lock = threading.Lock()
