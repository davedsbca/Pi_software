import pathlib
import unittest
from unittest import mock
from unittest import TestCase
from unittest.mock import Mock, MagicMock, patch

from PY_Motion.pmd_types import PMDAxis, PMDActivityStatus, PMDEventStatus, PMDSignalStatus
from m2 import M2, M2_CONFIG_FILE, M2_HOMED_STATE_FILE
from pole import POLE_USTEPS_PER_MM, POLE_MOTOR_MICROSTEPPING

POLE_MM_PER_STEP = 1 / POLE_USTEPS_PER_MM
M2_PITCH_PER_STEP = 9.40989
M2_ROLL_PER_STEP = 8.14922

class MockM2Config:
    unpatched_open = open
    config = """{"m2": {
        "fan_volts": 5,
        "pole": {
            "motor_drive_current": 1.0,
            "motor_hold_current": 0.1,
            "mechanical_zero_offset": 1.1
        },
        "pole_left": {
            "motor_drive_current": 1.2,
            "motor_hold_current": 0.2,
            "mechanical_zero_offset": 2.2
        },
        "pole_right": {
            "motor_drive_current": 1.3,
            "motor_hold_current": 0.3,
            "mechanical_zero_offset": 3.3
        },
        "software_limits": {
            "negative_limit": -4.5,
            "positive_limit": 4.5,
            "maximum_tilt": 14240.0
    } } }"""

    def open(self, *args, **kwargs):
        if args[0] == M2_CONFIG_FILE:
            return mock.mock_open(read_data=self.config)(*args, **kwargs)
        return self.unpatched_open(*args, **kwargs)


class MockPoleHoming:
    def __init__(self):
        self.calls = [0, 0, 0]

    def __call__(self, axis: PMDAxis):
        self.calls[axis.value] += 1
        if self.calls[axis.value] == 2:
            return PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT)
        if self.calls[axis.value] == 4:
            return PMDSignalStatus(PMDSignalStatus.POSITIVE_LIMIT)
        else:
            return PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)
    

class MockPolePositions:
    def __init__(self, pole_position, poleL_position, poleR_position):
        self._steps = round(pole_position * POLE_USTEPS_PER_MM) * POLE_MOTOR_MICROSTEPPING
        self._stepsL = round(poleL_position * POLE_USTEPS_PER_MM) * POLE_MOTOR_MICROSTEPPING
        self._stepsR = round(poleR_position * POLE_USTEPS_PER_MM) * POLE_MOTOR_MICROSTEPPING

    def __call__(self, axis: PMDAxis):
        if axis.value == 0:
            return  self._steps
        if axis.value == 1:
            return self._stepsL
        else:
            return self._stepsR


class MockM2Position:
    def __init__(self, focus, pitch, roll):
        self._steps = round(POLE_USTEPS_PER_MM * focus + 0.07085 * pitch) * POLE_MOTOR_MICROSTEPPING
        self._stepsL = round(POLE_USTEPS_PER_MM * focus - 0.03542 * pitch - 0.06136 * roll) * POLE_MOTOR_MICROSTEPPING
        self._stepsR = round(POLE_USTEPS_PER_MM * focus - 0.03542 * pitch + 0.06136 * roll) * POLE_MOTOR_MICROSTEPPING

    def __call__(self, axis: PMDAxis):
        if axis.value == 0:
            return  self._steps
        if axis.value == 1:
            return self._stepsL
        else:
            return self._stepsR


def UnhomeM2():
    pathlib.Path(M2_HOMED_STATE_FILE).unlink(missing_ok=True)


class TestGetM2(TestCase):

    def test_get_m2(self):
        """
        Test get_m2() gets the M2 stage
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        m2 = M2.get_m2(pmd, MagicMock())
        assert m2._pole._motor._microstepping == POLE_MOTOR_MICROSTEPPING
        assert m2._poleL._motor._microstepping == POLE_MOTOR_MICROSTEPPING
        assert m2._poleR._motor._microstepping == POLE_MOTOR_MICROSTEPPING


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

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())
            config = m2.get_config()['m2']

        assert config['fan_volts'] == 5
        assert config['pole']['motor_drive_current'] == 1.0
        assert config['pole']['motor_hold_current'] == 0.1
        assert config['pole']['mechanical_zero_offset'] == 1.1
        assert config['pole_left']['motor_drive_current'] == 1.2
        assert config['pole_left']['motor_hold_current'] == 0.2
        assert config['pole_left']['mechanical_zero_offset'] == 2.2
        assert config['pole_right']['motor_drive_current'] == 1.3
        assert config['pole_right']['motor_hold_current'] == 0.3
        assert config['pole_right']['mechanical_zero_offset'] == 3.3
        assert config['software_limits']['negative_limit'] == -4.5
        assert config['software_limits']['positive_limit'] == 4.5
        assert config['software_limits']['maximum_tilt'] == 14240.0


class TestGetPosition(TestCase):

    def test_get_position(self):
        """
        Test get_position() returns the current m2 stage position
        """

        # have the motion controller report the m2 is at 3.0mm
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)
        pmd.GetActualPosition = MockM2Position(3.0, 0.0, 0.0)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        focus, pitch, roll, at_negative_limit, at_positive_limit = m2.get_position()
        assert abs(focus - 3.0) < POLE_MM_PER_STEP
        assert abs(pitch - 0.0) < M2_PITCH_PER_STEP
        assert abs(roll - 0.0) < M2_ROLL_PER_STEP
        assert at_negative_limit is False
        assert at_positive_limit is False

    def test_get_position_at_negative_limit(self):
        """
        Test get_position() reports the negative limit
        """

        # have the motion controller report the negative limit is at -4.125mm
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.POSITIVE_LIMIT)
        pmd.GetActualPosition = MockM2Position(-4.125, 0.0, 0.0)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        focus, pitch, roll, at_negative_limit, at_positive_limit = m2.get_position()
        assert abs(focus - -4.125) < POLE_MM_PER_STEP
        assert abs(pitch - 0.0) < M2_PITCH_PER_STEP
        assert abs(roll - 0.0) < M2_ROLL_PER_STEP
        assert at_negative_limit is True
        assert at_positive_limit is False

    def test_get_position_at_positive_limit(self):
        """
        Test get_position() reports the positive limit
        """

        # have the motion controller report the positive limit is at 4.25mm
        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT)
        pmd.GetActualPosition = MockM2Position(4.25, 0.0, 0.0)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        focus, pitch, roll, at_negative_limit, at_positive_limit = m2.get_position()
        assert abs(focus - 4.25) < POLE_MM_PER_STEP
        assert abs(pitch - 0.0) < M2_PITCH_PER_STEP
        assert abs(roll - 0.0) < M2_ROLL_PER_STEP
        assert at_negative_limit is False
        assert at_positive_limit is True


class TestHome(TestCase):

    def test_homes_m2_stage(self):
        """
        Test home() moves m2 stage to zero position
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus = MockPoleHoming()
        pmd.GetEventStatus.return_value = PMDEventStatus(PMDEventStatus.BREAKPOINT1)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        UnhomeM2()

        assert m2.get_homed() is False
        assert m2.home() is True
        homing = m2.get_moving()
        assert homing is True

        # wait for homing to complete
        while homing:
            homing = m2.get_moving()

        assert m2.get_homed() is True
        focus, pitch, roll, at_negative_limit, at_positive_limit = m2.get_position()
        assert focus == 0.0
        assert pitch == 0.0
        assert roll == 0.0
        assert at_negative_limit is False
        assert at_positive_limit is False

    def test_cant_home_when_already_homing(self):
        """
        Test home() returns False when already homing
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition.return_value = 0
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus = MockPoleHoming()
        pmd.GetEventStatus.return_value = PMDEventStatus(PMDEventStatus.BREAKPOINT1)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        UnhomeM2()

        assert m2.get_homed() is False
        assert m2.home() is True
        homing = m2.get_moving()
        assert homing is True
        assert m2.home() is False

        # wait for homing to complete
        while homing:
            homing = m2.get_moving()


class TestChangeFocus(TestCase):

    def test_changes_focus(self):
        """
        Test change_focus(focus) moves focus to specified position
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition = MockM2Position(2.5, 0.0, 0.0)
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        assert m2.get_moving() is False
        moving, _ = m2.change_focus(2.5)
        assert moving is True

        # wait for position change to complete
        while moving:
            moving = m2.get_moving()

        assert abs(m2.get_focus() - 2.5) < POLE_MM_PER_STEP

    def test_cant_change_focus_when_already_moving(self):
        """
        Test change_focus() returns False when the M2 stage is moving
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition = MockM2Position(2.5, 0.0, 0.0)
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        assert m2.get_moving() is False
        moving, _ = m2.change_focus(2.5)
        assert moving is True
        changing, msg = m2.change_focus(2.5)
        assert changing is False
        assert 'in motion' in msg

        # wait for position change to complete
        while moving:
            moving = m2.get_moving()

    def test_rejects_focus_moves_into_limits(self):
        """
        Test attempts to move focus into a limit fail
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition = MockM2Position(0.0, 0.0, 0.0)
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        moving, msg = m2.change_focus(1.0)
        assert moving is False
        assert 'move into positive limit' in msg
        moving, msg = m2.change_focus(-1.0)
        assert moving is False
        assert 'move into negative limit' in msg


class TestChangePitch(TestCase):

    def test_changes_pitch(self):
        """
        Test change_pitch(pitch) adjusts pitch to specified position
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition = MockM2Position(0.0, 10000.0, 0.0)
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        assert m2.get_moving() is False
        moving, _ = m2.change_pitch(10000.0)
        assert moving is True

        # wait for position change to complete
        while moving:
            moving = m2.get_moving()

        assert abs(m2.get_pitch() - 10000.0) < M2_PITCH_PER_STEP

    def test_cant_change_pitch_when_already_moving(self):
        """
        Test change_pitch() returns False when the M2 stage is moving
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition = MockM2Position(0.0, 10000.0, 0.0)
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        assert m2.get_moving() is False
        moving, _ = m2.change_pitch(10000.0)
        assert moving is True
        changing, msg = m2.change_pitch(10000.0)
        assert changing is False
        assert 'in motion' in msg

        # wait for position change to complete
        while moving:
            moving = m2.get_moving()

    def test_rejects_pitch_moves_into_limits(self):
        """
        Test attempts to adjust pitch into a limit fail
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition = MockM2Position(0.0, 0.0, 0.0)
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        moving, msg = m2.change_pitch(10000.0)
        assert moving is False
        assert 'move into positive limit' in msg
        moving, msg = m2.change_pitch(-10000.0)
        assert moving is False
        assert 'move into negative limit' in msg


class TestChangeRoll(TestCase):

    def test_changes_roll(self):
        """
        Test change_roll(roll) adjusts roll to specified position
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition = MockM2Position(0.0, 0.0, 10000.0)
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        assert m2.get_moving() is False
        moving, _ = m2.change_roll(10000.0)
        assert moving is True

        # wait for position change to complete
        while moving:
            moving = m2.get_moving()

        assert abs(m2.get_roll() - 10000.0) < M2_ROLL_PER_STEP

    def test_cant_change_roll_when_already_moving(self):
        """
        Test change_roll() returns False when the M2 stage is moving
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition = MockM2Position(0.0, 0.0, 10000.0)
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NEGATIVE_LIMIT | PMDSignalStatus.POSITIVE_LIMIT)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        assert m2.get_moving() is False
        moving, _ = m2.change_roll(10000.0)
        assert moving is True
        changing, msg = m2.change_roll(10000.0)
        assert changing is False
        assert 'in motion' in msg

        # wait for position change to complete
        while moving:
            moving = m2.get_moving()

    def test_rejects_roll_moves_into_limits(self):
        """
        Test attempts to adjust roll into a limit fail
        """

        pmd = Mock()
        pmd.lock = MagicMock()
        pmd.ReadIO.return_value = 0
        pmd.GetActualPosition = MockM2Position(0.0, 0.0, 0.0)
        pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')
        pmd.GetSignalStatus.return_value = PMDSignalStatus(PMDSignalStatus.NONE)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        moving, msg = m2.change_roll(10000.0)
        assert moving is False
        assert 'move into negative limit' in msg
        moving, msg = m2.change_roll(-10000.0)
        assert moving is False
        assert 'move into positive limit' in msg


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
            # simulate stopping at focus position 2.9
            pmd.GetActualPosition.return_value = round(2.9 * POLE_USTEPS_PER_MM * POLE_MOTOR_MICROSTEPPING)
            pmd.GetActivityStatus.return_value = PMDActivityStatus(b'\x00\x00')

        pmd.SetStopMode = Mock(side_effect=mock_stop)

        with patch("builtins.open", MockM2Config().open) as mock_file:
            m2 = M2.get_m2(pmd, MagicMock())

        # set the m2 stage in motion to focus position 3.6
        changing, _ = m2.change_focus(3.6)
        assert changing is True
        moving = m2.get_moving()
        assert moving is True
        m2.stop()

        # wait for the motion to complete
        while moving:
            moving = m2.get_moving()

        assert abs(m2.get_focus() - 2.9) < POLE_MM_PER_STEP


if __name__ == '__main__':
    unittest.main()
