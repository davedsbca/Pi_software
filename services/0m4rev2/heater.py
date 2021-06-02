from __future__ import annotations
import atexit
import logging
import threading

from spidev import SpiDev

# constants, user configurable
HEATER_DUTY_CYCLE_SECONDS = 10.0

# heater SPI commands
SPI_COMMAND_SET_HEATER_POWER_OFF = bytes(b'\x07\x00')
SPI_COMMAND_SET_HEATER_POWER_ON = bytes(b'\x07\x01')

log = logging.getLogger()


class Heater:
    """Represents a 24V heating element which can be switched on or off

    The heater has a power setting which controls the amount of time it is
    switched on during a fixed duty cycle

    Note: a Heater object cannot be instantiated directly.  The heater
    is directly tied to the physical hardware present.  Use the
    :func:`~heater.Heater.get_heater` factory method to get the Heater object
    """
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
        self._duty_cycle = threading.Thread(target=self._execute_duty_cycle, daemon=True)
        self._duty_cycle.name = f'heater duty cycle (0x{id(self._duty_cycle):08X})'
        self._update_event = threading.Event()
        atexit.register(self._shutdown_duty_cycle)
        self._duty_cycle.start()

    @classmethod
    def get_heater(cls, spi: SpiDev, spi_lock: threading.Lock) -> Heater:
        """Retrieves the heater object instance

        :return: the Heater object representing the heating element
        """
        cls._spi = spi
        cls._spi_lock = spi_lock
        cls._heater = Heater(cls.__instantiation_key)
        return cls._heater

    def _execute_duty_cycle(self) -> None:
        """Method invoked by the run method of the duty cycle thread of the heater
        """
        timeout = None
        log.info(f'Thread {self._duty_cycle.name} starting')
        while self._run_duty_cycle:
            power_percent = self._power_percent
            if power_percent == 0:
                with Heater._spi_lock:
                    Heater._spi.xfer(SPI_COMMAND_SET_HEATER_POWER_OFF)
                self._power_on = False
                timeout = None
                log.info('Heater off')
            elif power_percent == 100:
                with Heater._spi_lock:
                    Heater._spi.xfer(SPI_COMMAND_SET_HEATER_POWER_ON)
                self._power_on = True
                timeout = None
                log.info('Heater on')
            else:
                if timeout is None:
                    log.info('Heater cycling')
                if self._power_on:
                    with Heater._spi_lock:
                        Heater._spi.xfer(SPI_COMMAND_SET_HEATER_POWER_OFF)
                    self._power_on = False
                    timeout = HEATER_DUTY_CYCLE_SECONDS * (100 - power_percent) / 100
                else:
                    with Heater._spi_lock:
                        Heater._spi.xfer(SPI_COMMAND_SET_HEATER_POWER_ON)
                    self._power_on = True
                    timeout = HEATER_DUTY_CYCLE_SECONDS * power_percent / 100
            self._update_event.wait(timeout)
            self._update_event.clear()

    def _shutdown_duty_cycle(self) -> None:
        """ Releases all system resources used by Heater object and cuts power to the heater
        """
        self._run_duty_cycle = False
        self._update_event.set()
        self._duty_cycle.join(1)
        if self._power_on:
            with Heater._spi_lock:
                Heater._spi.xfer(SPI_COMMAND_SET_HEATER_POWER_OFF)
            log.info('Heater off')
        log.info(f'Thread {self._duty_cycle.name} complete')

    @property
    def power_percent(self) -> int:
        """Current heater power setting as percent of maximum power (0 - 100)
        """
        return self._power_percent

    @power_percent.setter
    def power_percent(self, value: int) -> None:
        self._power_percent = value
        self._update_event.set()
