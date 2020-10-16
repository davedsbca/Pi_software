from __future__ import annotations
import atexit
import threading

from spidev import SpiDev

# constants, user configurable
HEATER_DUTY_CYCLE_SECONDS = 10.0

# heater SPI commands
SPI_COMMAND_SET_HEATER_POWER_OFF = bytes(b'\x07\x00')
SPI_COMMAND_SET_HEATER_POWER_ON = bytes(b'\x07\x01')


class Heater:
    __instantiation_key = object()
    _spi = None
    _spi_lock = None
    _heater = None

    def __init__(self, key: object):
        if key != Heater.__instantiation_key:
            raise TypeError('Heater instantiation prohibited; use factory method get_heater')
        self._power_percent = 0
        self._power_on = False
        self._run_duty_cycle = True
        self._duty_cycle = threading.Thread(name='heater duty cycle', target=self._execute_duty_cycle, daemon=True)
        self._update_event = threading.Event()
        atexit.register(self._shutdown_duty_cycle)
        self._duty_cycle.start()

    @classmethod
    def get_heater(cls, spi: SpiDev, spi_lock: threading.Lock) -> Heater:
        cls._spi = spi
        cls._spi_lock = spi_lock
        cls._heater = Heater(cls.__instantiation_key)
        return cls._heater

    def _execute_duty_cycle(self) -> None:
        print('Starting Heater duty cycle thread')
        while self._run_duty_cycle:
            if self._power_percent == 0:
                with Heater._spi_lock:
                    Heater._spi.xfer(SPI_COMMAND_SET_HEATER_POWER_OFF)
                self._power_on = False
                timeout = None
            elif self._power_percent == 100:
                with Heater._spi_lock:
                    Heater._spi.xfer(SPI_COMMAND_SET_HEATER_POWER_ON)
                self._power_on = True
                timeout = None
            else:
                if self._power_on:
                    with Heater._spi_lock:
                        Heater._spi.xfer(SPI_COMMAND_SET_HEATER_POWER_OFF)
                    self._power_on = False
                    timeout = HEATER_DUTY_CYCLE_SECONDS * (100 - self._power_percent) / 100
                else:
                    with Heater._spi_lock:
                        Heater._spi.xfer(SPI_COMMAND_SET_HEATER_POWER_ON)
                    self._power_on = True
                    timeout = HEATER_DUTY_CYCLE_SECONDS * self._power_percent / 100
            self._update_event.wait(timeout)
            self._update_event.clear()
        print('Exiting Heater duty cycle thread')

    def _shutdown_duty_cycle(self) -> None:
        self._run_duty_cycle = False
        self._update_event.set()
        self._duty_cycle.join(1)
        print('Heater duty cycle thread complete')

    @property
    def power_percent(self) -> int:
        return self._power_percent

    @power_percent.setter
    def power_percent(self, value: int) -> None:
        self._power_percent = value
        self._update_event.set()
