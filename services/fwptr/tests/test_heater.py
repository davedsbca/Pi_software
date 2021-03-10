import unittest
from unittest import TestCase
from unittest.mock import Mock, MagicMock, patch
import threading
import time
import types

from heater import Heater, SPI_COMMAND_SET_HEATER_POWER_ON, SPI_COMMAND_SET_HEATER_POWER_OFF

# import logging
# import sys
# import time
# log = logging.getLogger()
# log.level = logging.DEBUG
# formatter = logging.Formatter('%(asctime)s %(message)s', style='%')
# formatter.converter = time.gmtime
# formatter.default_time_format = '%Y-%m-%dT%H:%M:%S'
# formatter.default_msec_format = '%s.%03dZ'
# stream_handler = logging.StreamHandler(sys.stdout)
# stream_handler.setFormatter(formatter)
# log.addHandler(stream_handler)


class TestGetHeater(TestCase):

    def test_gets_heater(self):
        """
        Test get_heater() gets heater
        """

        heater = Heater.get_heater(Mock(), MagicMock())

        assert type(heater) is Heater
        assert heater.power_percent == 0


class TestPowerPercent(TestCase):

    def test_turns_heater_on(self):
        """
        Test setting power_percent to 100 turns heater on
        """

        spi = Mock()
        heater = Heater.get_heater(spi, MagicMock())
        # allow Heater duty thread to initialize
        time.sleep(0.001)
        spi.xfer.reset_mock()

        heater.power_percent = 100
        # allow Heater duty thread to run
        time.sleep(0.001)

        spi.xfer.assert_called_once()
        spi.xfer.assert_called_with(SPI_COMMAND_SET_HEATER_POWER_ON)

    def test_turns_heater_off(self):
        """
        Test setting power_percent to zero turns heater off
        """

        spi = Mock()
        heater = Heater.get_heater(spi, MagicMock())
        # allow Heater duty thread to initialize
        time.sleep(0.001)
        spi.xfer.reset_mock()

        heater.power_percent = 0
        # allow Heater duty thread to run
        time.sleep(0.001)

        spi.xfer.assert_called_once()
        spi.xfer.assert_called_with(SPI_COMMAND_SET_HEATER_POWER_OFF)

    def test_performs_duty_cycle(self):
        """
        Test setting power_percent to 50 performs the appropriate duty cycle
        """

        test_event = threading.Event()
        event_wait = test_event.wait
        wait_times = []

        def mock_wait(self, timeout=None):
            if timeout is None:
                return event_wait(timeout)
            wait_times.append(timeout)
            if len(wait_times) == 2:
                assert wait_times[0] == wait_times[1]
                wait_times.clear()
            return False

        test_event.wait = types.MethodType(mock_wait, test_event)

        with patch('heater.threading.Event') as mock_event:
            mock_event.return_value = test_event
            heater = Heater.get_heater(Mock(), MagicMock())
            # allow Heater duty thread to initialize
            time.sleep(0.001)

            heater.power_percent = 50
            # allow Heater duty thread to run
            time.sleep(0.01)

            heater.power_percent = 0
            # allow Heater duty thread to run
            time.sleep(0.001)


if __name__ == '__main__':
    unittest.main()
