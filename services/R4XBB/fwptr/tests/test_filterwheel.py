import unittest
from unittest import TestCase
from unittest.mock import Mock, MagicMock, patch, mock_open

from PY_Motion.pmd_types import PMDActivityStatus, PMDEventStatus, PMDSignalStatus
from filterwheel import Filterwheel

ONE_FILTERWHEEL_CONF = '''
{"filterwheels": [
    {"filterwheel": {
        "id": 0,
        "type": {
            "positions": 14
    }}}
]}
'''

TWO_FILTERWHEEL_CONF = '''
{"filterwheels": [
    {"filterwheel": {
        "id": 0,
        "type": {
            "positions": 14
    }}},
    {"filterwheel": {
        "id": 1,
        "type": {
            "positions": 10
    }}}
]}
'''


class TestGetFilterwheels(TestCase):

    def test_gets_filterwheels(self):
        """
        Test get_filterwheels() gets the filterwheels configured in /lco/etc/filterwheel.conf
        """

        with patch('builtins.open', mock_open(read_data=TWO_FILTERWHEEL_CONF)) as open_mock:
            filterwheels = Filterwheel.get_filterwheels(MagicMock(), MagicMock())
            open_mock.assert_called_with('/lco/etc/filterwheel.conf', 'rb')
        assert len(filterwheels) == 2
        assert filterwheels[0].filter_positions == 14
        assert filterwheels[1].filter_positions == 10


class TestGetPosition(TestCase):

    def test_gets_position(self):
        """
        Test get_position() returns the current filterwheel position
        """

        # have the motion controller report the wheel is in detent
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)
        # simulate the position sensor reporting the current position is 7
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer.return_value = [0x00, 0x00, 0x27]
        with patch('builtins.open', mock_open(read_data=ONE_FILTERWHEEL_CONF)):
            filterwheel = Filterwheel.get_filterwheels(pmd, fpga)[0]

        assert filterwheel.get_position() == 7

    def test_gets_unknown_position(self):
        """
        Test get_position() returns -1 when in an unknown position
        """

        # simulate the position sensor reporting the current position is unknown
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer.return_value = [0x00, 0x00, 0x00]
        with patch('builtins.open', mock_open(read_data=ONE_FILTERWHEEL_CONF)):
            filterwheel = Filterwheel.get_filterwheels(MagicMock(), fpga)[0]

        assert filterwheel.get_position() == -1

    def test_reports_wheel_in_motion(self):
        """
        Test get_position() returns 808 when wheel is moving
        """

        # have the motion controller report the wheel is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)
        # simulate the position sensor reporting moving from position 3 to 4
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer = Mock(side_effect=[[0x00, 0x00, 0x13], [0x00, 0x00, 0x24], [0x00, 0x00, 0x24]])
        with patch('builtins.open', mock_open(read_data=ONE_FILTERWHEEL_CONF)):
            filterwheel = Filterwheel.get_filterwheels(pmd, fpga)[0]
        # set the filterwheel in motion
        filterwheel.change_position(4)

        position = filterwheel.get_position()
        assert position == 808

        # wait for the motion to complete before allowing other tests to run
        while position == 808:
            position = filterwheel.get_position()


class TestGetEnvironment(TestCase):

    def test_gets_temperature_and_humidity(self):
        """
        Test get_environment() returns temperature and humidity
        """

        # simulate the sensor reading 23 C and 50% humidity
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer = Mock(side_effect=[[0x00, 0x00, 0x65, 0xC3, 0x36], [0x00, 0x00, 0x72, 0xB0, 0x5D]])
        with patch('builtins.open', mock_open(read_data=ONE_FILTERWHEEL_CONF)):
            filterwheel = Filterwheel.get_filterwheels(MagicMock(), fpga)[0]

        temperature, humidity = filterwheel.get_environment()
        assert round(temperature + 0.005, 2) == 23.0
        assert round(humidity + 0.005, 2) == 50.0


class TestGetStatus(TestCase):

    def test_gets_position_temperature_and_humidity(self):
        """
        Test get_status() returns position, temperature and humidity
        """

        # have the motion controller report the wheel is in detent
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)
        # simulate the sensors reading position 6, 25.5 C and 36% humidity
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer = Mock(
            side_effect=[[0x00, 0x00, 0x16], [0x00, 0x00, 0x69, 0x67, 0xBA], [0x00, 0x00, 0x56, 0x04, 0x79]]
        )
        with patch('builtins.open', mock_open(read_data=ONE_FILTERWHEEL_CONF)):
            filterwheel = Filterwheel.get_filterwheels(pmd, fpga)[0]

        position, temperature, humidity = filterwheel.get_status()
        assert position == 6
        assert round(temperature + 0.005, 2) == 25.5
        assert round(humidity + 0.005, 2) == 36.0


class TestHome(TestCase):

    def test_homes_filterwheel(self):
        """
        Test home() moves filterwheel to position zero
        """

        # have the motion controller report the wheel is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)
        pmd.GetEventStatus.return_value = PMDEventStatus(PMDEventStatus.BREAKPOINT1 | PMDEventStatus.CAPTURE_RECEIVED)
        # simulate the position sensor reporting moving from position 7 to 13 to 0
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer = Mock(
            side_effect=[
                [0x00, 0x00, 0x27], [0x00, 0x00, 0x2D],
                [0x00, 0x00, 0x1F], [0x00, 0x00, 0x1F], [0x00, 0x00, 0x1F], [0x00, 0x00, 0x1F]
            ]
        )
        with patch('builtins.open', mock_open(read_data=ONE_FILTERWHEEL_CONF)):
            filterwheel = Filterwheel.get_filterwheels(pmd, fpga)[0]

        assert filterwheel.home() is True

        # wait for homing to complete
        position = filterwheel.get_position()
        while position == 808:
            position = filterwheel.get_position()

        assert filterwheel.get_position() == 0

    def test_reports_wheel_in_motion(self):
        """
        Test home() returns false if wheel is already moving
        """

        # have the motion controller report the wheel is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)
        # simulate the position sensor reporting moving from position 3 to 4
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer = Mock(side_effect=[[0x00, 0x00, 0x13], [0x00, 0x00, 0x24], [0x00, 0x00, 0x24]])
        with patch('builtins.open', mock_open(read_data=ONE_FILTERWHEEL_CONF)):
            filterwheel = Filterwheel.get_filterwheels(pmd, fpga)[0]
        # set the filterwheel in motion
        filterwheel.change_position(4)

        assert filterwheel.home() is False

        # wait for the motion to complete before allowing other tests to run
        position = filterwheel.get_position()
        while position == 808:
            position = filterwheel.get_position()


class TestChangePosition(TestCase):

    def test_changes_filterwheel_position(self):
        """
        Test change_position() moves filterwheel to designated position
        """

        # have the motion controller report the wheel is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)
        # simulate the position sensor reporting moving from position 0 to 3
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer = Mock(side_effect=[[0x00, 0x00, 0x1F], [0x00, 0x00, 0x13], [0x00, 0x00, 0x13]])
        with patch('builtins.open', mock_open(read_data=ONE_FILTERWHEEL_CONF)):
            filterwheel = Filterwheel.get_filterwheels(pmd, fpga)[0]

        assert filterwheel.change_position(3) is True

        # wait for the motion to complete
        position = filterwheel.get_position()
        while position == 808:
            position = filterwheel.get_position()

        assert position == 3

    def test_reports_wheel_in_motion(self):
        """
        Test change_position() returns false if wheel is already moving
        """

        # have the motion controller report the wheel is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)
        # simulate the position sensor reporting moving from position 1 to 2
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer = Mock(side_effect=[[0x00, 0x00, 0x21], [0x00, 0x00, 0x22], [0x00, 0x00, 0x22]])
        with patch('builtins.open', mock_open(read_data=ONE_FILTERWHEEL_CONF)):
            filterwheel = Filterwheel.get_filterwheels(pmd, fpga)[0]
        # set the filterwheel in motion
        filterwheel.change_position(2)

        assert filterwheel.change_position(3) is False

        # wait for the motion to complete before allowing other tests to run
        position = filterwheel.get_position()
        while position == 808:
            position = filterwheel.get_position()


class TestStop(TestCase):

    def test_stops_wheel_in_motion(self):
        """
        Test stop() stops a moving filterwheel
        """

        # have the motion controller report the wheel is moving until SetStopMode() is called
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x04\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)
        # simulate the position sensor reporting the starting position is 0
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer.return_value = [0x00, 0x00, 0x1F]

        def mock_stop(axis, mode):
            # simulate stopping in an unknown position
            pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
            pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.HOME)
            fpga.xfer.return_value = [0x00, 0x00, 0x00]

        pmd.SetStopMode = Mock(side_effect=mock_stop)

        with patch('builtins.open', mock_open(read_data=ONE_FILTERWHEEL_CONF)):
            filterwheel = Filterwheel.get_filterwheels(pmd, fpga)[0]
        # set the filterwheel in motion
        filterwheel.change_position(1)

        position = filterwheel.get_position()
        assert position == 808
        filterwheel.stop()

        # wait for the motion to complete
        while position == 808:
            position = filterwheel.get_position()

        assert position == -1


if __name__ == '__main__':
    unittest.main()
