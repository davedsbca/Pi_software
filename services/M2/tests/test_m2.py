import unittest
from unittest import TestCase
from unittest.mock import Mock, MagicMock, patch, mock_open

from PY_Motion.pmd_types import PMDActivityStatus, PMDEventStatus, PMDSignalStatus
from m2 import M2, POLE_STEPS_PER_MM, FOCUS_MOTOR_DRIVE_CURRENT_AMPS, POLE_MOTOR_MICROSTEPPING
from pole import POLE_STEPS_PER_MM, POLE_MOTOR_MICROSTEPPING

DEFAULT_M2_CONFIG = {
    'm2': {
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
        }
    }
}


class TestGetFocus(TestCase):

    def test_get_m2(self):
        """
        Test get_m2() gets the M2 stage
        """

        m2 = M2.get_m2(MagicMock(), MagicMock())
        assert m2._poleN._motor._microstepping == POLE_MOTOR_MICROSTEPPING
        assert m2._poleW._motor._microstepping == POLE_MOTOR_MICROSTEPPING
        assert m2._poleE._motor._microstepping == POLE_MOTOR_MICROSTEPPING


class TestGetConfig(TestCase):

    def test_get_config(self):
        """
        Test get_config() returns the current M2 stage configuration
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)
        pmd.GetActualPosition.return_value = 0

        # simulate configuration of mechanical_zero_offset at -0.45mm
        cfg = DEFAULT_M2_CONFIG
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            m2 = M2.get_m2(pmd)

        mechanical_zero_offset, encoder_disabled = m2.get_config()
        assert mechanical_zero_offset == -0.45
        assert encoder_disabled == False

    def test_get_config_with_encoder_disabled(self):
        """
        Test get_config() returns the a m2 stage configuration with the encoder disabled
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)
        pmd.GetActualPosition.return_value = 0

        # simulate configuration of mechanical_zero_offset at 3.33mm and encoder disabled
        cfg = DEFAULT_M2_CONFIG
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            m2 = M2.get_m2(pmd)

        mechanical_zero_offset, encoder_disabled = m2.get_config()
        assert mechanical_zero_offset == 3.33
        assert encoder_disabled == True


class TestGetStatus(TestCase):

    def test_get_status(self):
        """
        Test get_status() returns the current m2 stage status
        """

        # have the motion controller report the m2 is at 3.0mm
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)
        pmd.GetActualPosition.return_value = round(3.0 * POLE_STEPS_PER_MM * POLE_MOTOR_MICROSTEPPING)

        cfg = DEFAULT_M2_CONFIG
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            m2 = M2.get_m2(pmd)

        position, homing, moving, at_negative_limit, at_positive_limit = m2.get_status()
        assert position == 3.0
        assert homing == False
        assert moving == False
        assert at_negative_limit == False
        assert at_positive_limit == False

    def test_get_status_at_negative_limit(self):
        """
        Test get_status() reports the negative limit
        """

        # have the motion controller report the negative limit is at -22.5mm
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.POSITIVE_LIMIT)
        pmd.GetActualPosition.return_value = round(-22.5 * POLE_STEPS_PER_MM * POLE_MOTOR_MICROSTEPPING)

        cfg = DEFAULT_M2_CONFIG
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            m2 = M2.get_m2(pmd)

        position, homing, moving, at_negative_limit, at_positive_limit = m2.get_status()
        assert position == -22.5
        assert homing == False
        assert moving == False
        assert at_negative_limit == True
        assert at_positive_limit == False

    def test_get_status_at_positive_limit(self):
        """
        Test get_status() reports the positive limit
        """

        # have the motion controller report the positive limit is at 23.25mm
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT)
        pmd.GetActualPosition.return_value = round(23.25 * POLE_STEPS_PER_MM * POLE_MOTOR_MICROSTEPPING)

        cfg = DEFAULT_M2_CONFIG
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            m2 = M2.get_m2(pmd)

        position, homing, moving, at_negative_limit, at_positive_limit = m2.get_status()
        assert position == 23.25
        assert homing == False
        assert moving == False
        assert at_negative_limit == False
        assert at_positive_limit == True


class TestHome(TestCase):

    def test_homes_m2_stage(self):
        """
        Test home() moves m2 stage to zero position
        """

        # have the motion controller report the stage moves to the negative limit
        # and is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        no_limits = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)
        negative_limit = PMDSignalStatus(PMDSignalStatus.POSITIVE_LIMIT)
        pmd.GetSignalStatus = Mock(side_effect=[no_limits, negative_limit])
        pmd.GetEventStatus.return_value = PMDEventStatus(PMDEventStatus.BREAKPOINT1)

        # simulate configuration of mechanical_zero_offset at 1.0mm
        cfg = '{"m2":{"mechanical_zero_offset":1.0, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            m2 = M2.get_m2(pmd)

        assert m2.get_homing() is False
        assert m2.home() is True
        homing = m2.get_homing()
        assert homing is True

        # wait for homing to complete
        while homing:
            homing = m2.get_homing()

        assert m2.get_position() == 0.0

    def test_cant_home_when_already_homing(self):
        """
        Test home() returns False when already homing
        """

        # have the motion controller report the stage moves to the negative limit
        # and is already done moving when asked to move
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        no_limits = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)
        negative_limit = PMDSignalStatus(PMDSignalStatus.POSITIVE_LIMIT)
        pmd.GetSignalStatus = Mock(side_effect=[no_limits, negative_limit])
        pmd.GetEventStatus.return_value = PMDEventStatus(PMDEventStatus.BREAKPOINT1)

        # simulate configuration of mechanical_zero_offset at 1.0mm
        cfg = '{"m2":{"mechanical_zero_offset":1.0, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            m2 = M2.get_m2(pmd)

        assert m2.get_homing() is False
        assert m2.home() is True
        homing = m2.get_homing()
        assert homing is True
        assert m2.home() is False

        # wait for homing to complete
        while homing:
            homing = m2.get_homing()


class TestChangePosition(TestCase):

    def test_changes_m2_stage_position(self):
        """
        Test change_position moves m2 to specified position
        """

        position = 12.4

        # have the motion controller report the stage is already done moving when asked to move
        # and simulate moving from position 0.0 to the designated position
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition = Mock(side_effect=[0, 0, round(position * POLE_STEPS_PER_MM * POLE_MOTOR_MICROSTEPPING)])
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)

        # simulate configuration of mechanical_zero_offset at 0.0mm
        cfg = DEFAULT_M2_CONFIG
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            m2 = M2.get_m2(pmd)

        assert m2.get_moving() is False
        changing, _ =  m2.change_position(position)
        assert changing is True
        moving = m2.get_moving()
        assert moving is True

        # wait for position change to complete
        while moving:
            moving = m2.get_moving()

        assert m2.get_position() == position

    def test_cant_change_position_when_position_is_changing(self):
        """
        Test change_position() returns False when the position is changing
        """

        position = 12.4

        # have the motion controller report the stage is already done moving when asked to move
        # and simulate moving from position 0.0 to the designated position
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)

        # simulate configuration of mechanical_zero_offset at 0.0mm
        cfg = DEFAULT_M2_CONFIG
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            m2 = M2.get_m2(pmd)

        assert m2.get_moving() is False
        changing, _ =  m2.change_position(position)
        assert changing is True
        moving = m2.get_moving()
        assert moving is True
        changing, msg =  m2.change_position(position)
        assert changing is False
        assert 'in motion' in msg

        # wait for position change to complete
        while moving:
            moving = m2.get_moving()

    def test_rejects_moves_into_limit(self):
        """
        Test attempts to move into a limit fail
        """

        # have the motion controller report the stage is already done moving when asked to move
        # and both limits are triggered
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)

        # simulate configuration of mechanical_zero_offset at 0.0mm
        cfg = DEFAULT_M2_CONFIG
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            m2 = M2.get_m2(pmd)

        changing, msg = m2.change_position(1.0)
        assert changing is False
        assert 'move into positive limit' in msg
        changing, msg = m2.change_position(-1.0)
        assert changing is False
        assert 'move into negative limit' in msg


class TestStop(TestCase):

    def test_stops_m2_stage(self):
        """
        Test stop() stops the m2 stage when it is moving
        """

        # have the motion controller report the m2 stage is moving until SetStopMode() is called
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x04\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)

        def mock_stop(axis, mode):
            # simulate stopping at position 6.3
            pmd.GetActualPosition.return_value = round(6.3 * POLE_STEPS_PER_MM * POLE_MOTOR_MICROSTEPPING)
            pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')

        pmd.SetStopMode = Mock(side_effect=mock_stop)

        # simulate configuration of mechanical_zero_offset at 0.0mm
        cfg = DEFAULT_M2_CONFIG
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            m2 = M2.get_m2(pmd)

        # set the m2 stage in motion to position 11.2
        changing, _ = m2.change_position(11.2)
        assert changing is True
        moving = m2.get_moving()
        assert moving is True
        m2.stop()

        # wait for the motion to complete
        while moving:
            moving = m2.get_moving()

        assert m2.get_position() == 6.3


if __name__ == '__main__':
    unittest.main()
