import unittest
from unittest import TestCase
from unittest.mock import Mock, MagicMock

from PY_Motion.pmd_types import PMDActivityStatus, PMDEventStatus, PMDSignalStatus
from aguwheel import AGUWheel, AW_WHEEL_POSITIONS


class TestGetWheel(TestCase):

    def test_gets_wheel(self):
        """
        Test get_wheel() gets the AGU wheel
        """

        aguwheel = AGUWheel.get_wheel(MagicMock(), MagicMock())
        assert aguwheel._motor.axis.value == 1
        assert aguwheel.wheel_positions == AW_WHEEL_POSITIONS


class TestGetPosition(TestCase):

    def test_gets_position(self):
        """
        Test get_position() returns the current wheel position
        """

        # have the motion controller report the wheel is in detent
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)
        # simulate the position sensor reporting the current position is 2
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer.return_value = [0x00, 0x00, 0x09]
        aguwheel = AGUWheel.get_wheel(pmd, fpga)

        assert aguwheel.get_position() == 2

    def test_gets_unknown_position(self):
        """
        Test get_position() returns -1 when in an unknown position
        """

        # simulate the position sensor reporting the current position is unknown
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer.return_value = [0x00, 0x00, 0x00]
        aguwheel = AGUWheel.get_wheel(MagicMock(), fpga)

        assert aguwheel.get_position() == -1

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
        # simulate the position sensor reporting the starting position is 3
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer.return_value = [0x00, 0x00, 0x02]
        aguwheel = AGUWheel.get_wheel(pmd, fpga)
        # set the filterwheel in motion
        aguwheel.change_position(4)

        position = aguwheel.get_position()
        assert position == 808

        # wait for the motion to complete before allowing other tests to run
        while position == 808:
            position = aguwheel.get_position()


class TestHome(TestCase):

    def test_homes_wheel(self):
        """
        Test home() moves wheel to position zero
        """

        # have the motion controller report the wheel is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)
        pmd.GetEventStatus.return_value = PMDEventStatus(PMDEventStatus.BREAKPOINT1 | PMDEventStatus.CAPTURE_RECEIVED)
        # simulate the position sensor reporting moving from position 3 to 4 to 0
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer = Mock(
            side_effect=[
                [0x00, 0x00, 0x02], [0x00, 0x00, 0x01],
                [0x00, 0x00, 0x0F], [0x00, 0x00, 0x0F], [0x00, 0x00, 0x0F], [0x00, 0x00, 0x0F]
            ]
        )
        aguwheel = AGUWheel.get_wheel(pmd, fpga)

        assert aguwheel.home() is True

        # wait for homing to complete
        position = aguwheel.get_position()
        while position == 808:
            position = aguwheel.get_position()

        assert aguwheel.get_position() == 0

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
        # simulate the position sensor reporting the starting position is 3
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer.return_value = [0x00, 0x00, 0x02]
        aguwheel = AGUWheel.get_wheel(pmd, fpga)
        # set the filterwheel in motion
        aguwheel.change_position(4)

        assert aguwheel.home() is False

        # wait for the motion to complete before allowing other tests to run
        position = aguwheel.get_position()
        while position == 808:
            position = aguwheel.get_position()


class TestChangePosition(TestCase):

    def test_changes_wheel_position(self):
        """
        Test change_position() moves wheel to designated position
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
        fpga.xfer = Mock(side_effect=[[0x00, 0x00, 0x0F], [0x00, 0x00, 0x02], [0x00, 0x00, 0x02]])
        aguwheel = AGUWheel.get_wheel(pmd, fpga)

        assert aguwheel.change_position(3) is True

        # wait for the motion to complete
        position = aguwheel.get_position()
        while position == 808:
            position = aguwheel.get_position()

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
        # simulate the position sensor reporting the starting position is 1
        fpga = Mock()
        fpga.lock = MagicMock()
        fpga.xfer.return_value = [0x00, 0x00, 0x08]
        aguwheel = AGUWheel.get_wheel(pmd, fpga)
        # set the filterwheel in motion
        aguwheel.change_position(2)

        assert aguwheel.change_position(3) is False

        # wait for the motion to complete before allowing other tests to run
        position = aguwheel.get_position()
        while position == 808:
            position = aguwheel.get_position()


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
        fpga.xfer.return_value = [0x00, 0x00, 0x0F]

        def mock_stop(axis, mode):
            # simulate stopping in an unknown position
            pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
            pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.HOME)
            fpga.xfer.return_value = [0x00, 0x00, 0x00]

        pmd.SetStopMode = Mock(side_effect=mock_stop)

        aguwheel = AGUWheel.get_wheel(pmd, fpga)
        # set the filterwheel in motion
        aguwheel.change_position(1)

        position = aguwheel.get_position()
        assert position == 808
        aguwheel.stop()

        # wait for the motion to complete
        while position == 808:
            position = aguwheel.get_position()

        assert position == -1


if __name__ == '__main__':
    unittest.main()
