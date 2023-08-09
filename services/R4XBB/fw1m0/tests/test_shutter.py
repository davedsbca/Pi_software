import time
import unittest
from unittest import TestCase
from unittest.mock import Mock, MagicMock, patch, mock_open

from PY_Motion.pmd_types import PMDActivityStatus, PMDEventStatus, PMDSignalStatus
from shutter import Shutter, SHUTTER_STEPS_PER_REV, SHUTTER_MOTOR_DRIVE_CURRENT_AMPS, SHUTTER_MOTOR_MICROSTEPPING


DEFAULT_SHUTTER_CFG = '{"shutter":{"mechanical_zero_offset":0.0, "open_position":-112.1, "close_1_position":0.0, "close_2_position":-224.2}}'
SHUTTER_EXPOSURE_TIME_TOLERANCE_SECS = 0.02


class TestGetShutter(TestCase):

    def test_get_shutter(self):
        """
        Test get_shutter() gets the shutter
        """

        shutter = Shutter.get_shutter(MagicMock())
        assert shutter._motor.drive_current == SHUTTER_MOTOR_DRIVE_CURRENT_AMPS
        assert shutter._motor._microstepping == SHUTTER_MOTOR_MICROSTEPPING
        assert shutter._motor.axis.value == 3


class TestGetConfig(TestCase):

    def test_get_config(self):
        """
        Test get_config() returns the current shutter configuration
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)
        pmd.GetActualPosition.return_value = 0

        # simulate configuration of shutter with non-default values
        cfg = '{"shutter":{"mechanical_zero_offset":-2.0, "open_position":-98.0, "close_1_position":5.0, "close_2_position":-196.0}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        mechanical_zero_offset, open_position, close_1_position, close_2_position = shutter.get_config()
        assert abs(mechanical_zero_offset - -2.0) < 360.0 / SHUTTER_STEPS_PER_REV
        assert abs(open_position - -98.0) < 360.0 / SHUTTER_STEPS_PER_REV
        assert abs(close_1_position - 5.0) < 360.0 / SHUTTER_STEPS_PER_REV
        assert abs(close_2_position - -196.0) < 360.0 / SHUTTER_STEPS_PER_REV


class TestGetStatus(TestCase):

    def test_get_status(self):
        """
        Test get_status() returns the current shutter status
        """

        # have the motion controller report the shutter is at the primary closed position
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)
        pmd.GetActualPosition.return_value = 0

        with patch("builtins.open", mock_open(read_data=DEFAULT_SHUTTER_CFG)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        exposing, homing, moving, is_open, position = shutter.get_status()
        assert exposing is False
        assert homing is False
        assert moving is False
        assert is_open is False
        assert position == 0.0

    def test_get_status_at_open_position(self):
        """
        Test get_status() reports the shutter is open
        """

        # have the motion controller report the shutter is at the open position
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)
        pmd.GetActualPosition.return_value = round(-112.1 * SHUTTER_STEPS_PER_REV / 360.0 * SHUTTER_MOTOR_MICROSTEPPING)

        with patch("builtins.open", mock_open(read_data=DEFAULT_SHUTTER_CFG)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        exposing, homing, moving, is_open, position = shutter.get_status()
        assert exposing is False
        assert homing is False
        assert moving is False
        assert is_open is True
        assert abs(position - -112.1) < 360.0 / SHUTTER_STEPS_PER_REV

    def test_get_status_at_close_2_position(self):
        """
        Test get_status() reports the shutter is open
        """

        # have the motion controller report the shutter is at the secondary closed position
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)
        pmd.GetActualPosition.return_value = round(-224.2 * SHUTTER_STEPS_PER_REV / 360.0 * SHUTTER_MOTOR_MICROSTEPPING)

        with patch("builtins.open", mock_open(read_data=DEFAULT_SHUTTER_CFG)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        exposing, homing, moving, is_open, position = shutter.get_status()
        assert exposing is False
        assert homing is False
        assert moving is False
        assert is_open is False
        assert abs(position - -224.2) < 360.0 / SHUTTER_STEPS_PER_REV


class TestHome(TestCase):

    def test_homes_shutter(self):
        """
        Test home() moves shutter to zero position
        """

        # have the motion controller report the shutter moves to the index position
        # and is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        at_index = PMDSignalStatus(PMDSignalStatus.NONE)
        no_index = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)
        pmd.GetSignalStatus = Mock(side_effect=[no_index, no_index, at_index])
        pmd.GetEventStatus.return_value = PMDEventStatus(PMDEventStatus.BREAKPOINT1)

        # simulate configuration of mechanical_zero_offset at 2.0 degrees
        cfg = '{"shutter":{"mechanical_zero_offset":2.0, "open_position":-112.1, "close_1_position":0.0, "close_2_position":-224.2}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        assert shutter.get_homing() is False
        homing, _ = shutter.home()
        assert homing is True
        homing = shutter.get_homing()
        assert homing is True

        # wait for homing to complete
        while homing:
            homing = shutter.get_homing()

        assert shutter.get_position() == 0.0

    def test_cant_home_when_already_homing(self):
        """
        Test home() returns False when already homing
        """

        # have the motion controller report the shutter moves to the index position
        # and is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        at_index = PMDSignalStatus(PMDSignalStatus.NONE)
        no_index = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)
        pmd.GetSignalStatus = Mock(side_effect=[no_index, no_index, at_index])
        pmd.GetEventStatus.return_value = PMDEventStatus(PMDEventStatus.BREAKPOINT1)

        with patch("builtins.open", mock_open(read_data=DEFAULT_SHUTTER_CFG)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        assert shutter.get_homing() is False
        homing, _ = shutter.home()
        assert homing is True
        homing = shutter.get_homing()
        assert homing is True
        second_homing, msg = shutter.home()
        assert second_homing is False
        assert 'in motion' in msg

        # wait for homing to complete
        while homing:
            homing = shutter.get_homing()


class TestChangePosition(TestCase):

    def test_changes_shutter_position(self):
        """
        Test change_position moves shutter to specified position
        """

        position = -112.1

        # have the motion controller report the shutter is already done moving when asked to move
        # and simulate moving from position 0.0 to the designated position
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        actual_position = round(position * SHUTTER_STEPS_PER_REV / 360.0 * SHUTTER_MOTOR_MICROSTEPPING)
        pmd.GetActualPosition = Mock(side_effect=[0, actual_position, actual_position])
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)

        with patch("builtins.open", mock_open(read_data=DEFAULT_SHUTTER_CFG)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        assert shutter.get_moving() is False
        changing, _ =  shutter.change_position(position)
        assert changing is True
        moving = shutter.get_moving()
        assert moving is True

        # wait for position change to complete
        while moving:
            moving = shutter.get_moving()

        assert abs(shutter.get_position() - position) < 360.0 / SHUTTER_STEPS_PER_REV

    def test_cant_change_position_when_position_is_changing(self):
        """
        Test change_position() returns False when the position is changing
        """

        position = -112.1

        # have the motion controller report the shutter is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        actual_position = round(position * SHUTTER_STEPS_PER_REV / 360.0 * SHUTTER_MOTOR_MICROSTEPPING)
        pmd.GetActualPosition = Mock(side_effect=[0, actual_position, actual_position])
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)

        with patch("builtins.open", mock_open(read_data=DEFAULT_SHUTTER_CFG)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        assert shutter.get_moving() is False
        changing, _ =  shutter.change_position(position)
        assert changing is True
        moving = shutter.get_moving()
        assert moving is True
        changing, msg =  shutter.change_position(position)
        assert changing is False
        assert 'in motion' in msg

        # wait for position change to complete
        while moving:
            moving = shutter.get_moving()


class TestStop(TestCase):

    def test_stops_shutter(self):
        """
        Test stop() stops the shutter when it is moving
        """

        # have the motion controller report the shutter is moving until SetStopMode() is called
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x04\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)

        def mock_stop(axis, mode):
            # simulate stopping at position 6.3
            pmd.GetActualPosition.return_value = round(6.3 * SHUTTER_STEPS_PER_REV / 360.0 * SHUTTER_MOTOR_MICROSTEPPING)
            pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')

        pmd.SetStopMode = Mock(side_effect=mock_stop)

        with patch("builtins.open", mock_open(read_data=DEFAULT_SHUTTER_CFG)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        # set the shutter in motion to open position
        changing, _ = shutter.change_position(-112.1)
        assert changing is True
        moving = shutter.get_moving()
        assert moving is True
        shutter.stop()

        # wait for the motion to complete
        while moving:
            moving = shutter.get_moving()

        assert abs(shutter.get_position() - 6.3) < 360.0 / SHUTTER_STEPS_PER_REV


class TestExposure(TestCase):

    def test_expose(self):
        """
        Test expose() performs an exposure
        """

        # have the motion controller report the shutter is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)

        with patch("builtins.open", mock_open(read_data=DEFAULT_SHUTTER_CFG)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        assert shutter.get_exposing() is False
        # take a one second exposure
        exposing, _ =  shutter.expose(1.0, True)
        assert exposing is True
        exposing = shutter.get_exposing()
        assert exposing is True
        duration, light, utstart, utstop, clock_error = shutter.get_exposure()
        assert duration == 1.0
        assert light is True
        assert utstop == 0.0
        assert clock_error == 0.0

        # wait for exposure to complete
        while exposing:
            exposing = shutter.get_exposing()

        duration, light, utstart, utstop, clock_error = shutter.get_exposure()
        assert duration == 1.0
        assert light is True
        assert abs((utstop - utstart) - 1.0) < SHUTTER_EXPOSURE_TIME_TOLERANCE_SECS
        assert clock_error != 0.0

    def test_cant_expose_when_already_exposing(self):
        """
        Test expose() returns False when an exposure is already in progress
        """

        # have the motion controller report the shutter is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)

        with patch("builtins.open", mock_open(read_data=DEFAULT_SHUTTER_CFG)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        assert shutter.get_exposing() is False
        exposing, _ =  shutter.expose(1.0, True)
        assert exposing is True
        exposing = shutter.get_exposing()
        assert exposing is True
        exposing, msg =  shutter.expose(1.0, True)
        assert exposing is False
        assert 'in progress' in msg

        # wait for exposure to complete
        while exposing:
            exposing = shutter.get_exposing()


class TestStopExposure(TestCase):

    def test_stops_exposure(self):
        """
        Test stop_exposure() stops an exposure in progress
        """

        # have the motion controller report the shutter is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.ENCODER_INDEX)

        with patch("builtins.open", mock_open(read_data=DEFAULT_SHUTTER_CFG)) as mock_file:
            shutter = Shutter.get_shutter(pmd)

        assert shutter.get_exposing() is False
        exposing, _ =  shutter.expose(1.0, True)
        assert exposing is True

        time.sleep(0.5)
        shutter.stop_exposure()

        # wait for exposure to complete
        while exposing:
            exposing = shutter.get_exposing()

        duration, light, utstart, utstop, clock_error = shutter.get_exposure()
        assert duration == 1.0
        assert light is True
        assert (utstop - utstart) < 0.6
        assert clock_error != 0.0


if __name__ == '__main__':
    unittest.main()
