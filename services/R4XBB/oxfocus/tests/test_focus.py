import unittest
from unittest import TestCase
from unittest.mock import Mock, MagicMock, patch, mock_open

from PY_Motion.pmd_types import PMDActivityStatus, PMDEventStatus, PMDSignalStatus
from focus import Focus, FOCUS_STAGE_STEPS_PER_MM, FOCUS_MOTOR_DRIVE_CURRENT_AMPS, FOCUS_MOTOR_MICROSTEPPING


class TestGetFocus(TestCase):

    def test_get_focus(self):
        """
        Test get_focus() gets the focus stage
        """

        focus = Focus.get_focus(MagicMock())
        assert focus._motor._drive_current == FOCUS_MOTOR_DRIVE_CURRENT_AMPS
        assert focus._motor._microstepping == FOCUS_MOTOR_MICROSTEPPING


class TestGetConfig(TestCase):

    def test_get_config(self):
        """
        Test get_config() returns the current focus stage configuration
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)
        pmd.GetActualPosition.return_value = 0

        # simulate configuration of mechanical_zero_offset at -0.45mm
        cfg = '{"focus":{"mechanical_zero_offset":-0.45, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            focus = Focus.get_focus(pmd)

        mechanical_zero_offset, encoder_disabled = focus.get_config()
        assert mechanical_zero_offset == -0.45
        assert encoder_disabled == False

    def test_get_config_with_encoder_disabled(self):
        """
        Test get_config() returns the a focus stage configuration with the encoder disabled
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)
        pmd.GetActualPosition.return_value = 0

        # simulate configuration of mechanical_zero_offset at 3.33mm and encoder disabled
        cfg = '{"focus":{"mechanical_zero_offset":3.33, "encoder_disabled":true}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            focus = Focus.get_focus(pmd)

        mechanical_zero_offset, encoder_disabled = focus.get_config()
        assert mechanical_zero_offset == 3.33
        assert encoder_disabled == True


class TestGetStatus(TestCase):

    def test_get_status(self):
        """
        Test get_status() returns the current focus stage status
        """

        # have the motion controller report the focus is at 3.0mm
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)
        pmd.GetActualPosition.return_value = round(3.0 * FOCUS_STAGE_STEPS_PER_MM * FOCUS_MOTOR_MICROSTEPPING)

        cfg = '{"focus":{"mechanical_zero_offset":0.0, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            focus = Focus.get_focus(pmd)

        position, homing, moving, at_negative_limit, at_positive_limit = focus.get_status()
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
        pmd.GetActualPosition.return_value = round(-22.5 * FOCUS_STAGE_STEPS_PER_MM * FOCUS_MOTOR_MICROSTEPPING)

        cfg = '{"focus":{"mechanical_zero_offset":0.0, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            focus = Focus.get_focus(pmd)

        position, homing, moving, at_negative_limit, at_positive_limit = focus.get_status()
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
        pmd.GetActualPosition.return_value = round(23.25 * FOCUS_STAGE_STEPS_PER_MM * FOCUS_MOTOR_MICROSTEPPING)

        cfg = '{"focus":{"mechanical_zero_offset":0.0, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            focus = Focus.get_focus(pmd)

        position, homing, moving, at_negative_limit, at_positive_limit = focus.get_status()
        assert position == 23.25
        assert homing == False
        assert moving == False
        assert at_negative_limit == False
        assert at_positive_limit == True


class TestHome(TestCase):

    def test_homes_focus_stage(self):
        """
        Test home() moves focus stage to zero position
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
        cfg = '{"focus":{"mechanical_zero_offset":1.0, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            focus = Focus.get_focus(pmd)

        assert focus.get_homing() is False
        assert focus.home() is True
        homing = focus.get_homing()
        assert homing is True

        # wait for homing to complete
        while homing:
            homing = focus.get_homing()

        assert focus.get_position() == 0.0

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
        cfg = '{"focus":{"mechanical_zero_offset":1.0, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            focus = Focus.get_focus(pmd)

        assert focus.get_homing() is False
        assert focus.home() is True
        homing = focus.get_homing()
        assert homing is True
        assert focus.home() is False

        # wait for homing to complete
        while homing:
            homing = focus.get_homing()


class TestChangePosition(TestCase):

    def test_changes_focus_stage_position(self):
        """
        Test change_position moves focus to specified position
        """

        position = 12.4

        # have the motion controller report the stage is already done moving when asked to move
        # and simulate moving from position 0.0 to the designated position
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition = Mock(side_effect=[0, 0, round(position * FOCUS_STAGE_STEPS_PER_MM * FOCUS_MOTOR_MICROSTEPPING)])
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)

        # simulate configuration of mechanical_zero_offset at 0.0mm
        cfg = '{"focus":{"mechanical_zero_offset":0.0, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            focus = Focus.get_focus(pmd)

        assert focus.get_moving() is False
        changing, _ =  focus.change_position(position)
        assert changing is True
        moving = focus.get_moving()
        assert moving is True

        # wait for position change to complete
        while moving:
            moving = focus.get_moving()

        assert focus.get_position() == position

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
        cfg = '{"focus":{"mechanical_zero_offset":0.0, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            focus = Focus.get_focus(pmd)

        assert focus.get_moving() is False
        changing, _ =  focus.change_position(position)
        assert changing is True
        moving = focus.get_moving()
        assert moving is True
        changing, msg =  focus.change_position(position)
        assert changing is False
        assert 'in motion' in msg

        # wait for position change to complete
        while moving:
            moving = focus.get_moving()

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
        cfg = '{"focus":{"mechanical_zero_offset":0.0, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            focus = Focus.get_focus(pmd)

        changing, msg = focus.change_position(1.0)
        assert changing is False
        assert 'move into positive limit' in msg
        changing, msg = focus.change_position(-1.0)
        assert changing is False
        assert 'move into negative limit' in msg


class TestStop(TestCase):

    def test_stops_focus_stage(self):
        """
        Test stop() stops the focus stage when it is moving
        """

        # have the motion controller report the focus stage is moving until SetStopMode() is called
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x04\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)

        def mock_stop(axis, mode):
            # simulate stopping at position 6.3
            pmd.GetActualPosition.return_value = round(6.3 * FOCUS_STAGE_STEPS_PER_MM * FOCUS_MOTOR_MICROSTEPPING)
            pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')

        pmd.SetStopMode = Mock(side_effect=mock_stop)

        # simulate configuration of mechanical_zero_offset at 0.0mm
        cfg = '{"focus":{"mechanical_zero_offset":0.0, "encoder_disabled":false}}'
        with patch("builtins.open", mock_open(read_data=cfg)) as mock_file:
            focus = Focus.get_focus(pmd)

        # set the focus stage in motion to position 11.2
        changing, _ = focus.change_position(11.2)
        assert changing is True
        moving = focus.get_moving()
        assert moving is True
        focus.stop()

        # wait for the motion to complete
        while moving:
            moving = focus.get_moving()

        assert focus.get_position() == 6.3


if __name__ == '__main__':
    unittest.main()
