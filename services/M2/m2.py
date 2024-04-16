from __future__ import annotations
import json
from pathlib import Path
import time
import typing

from fpga import FPGAInterface
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *
from motor import MOTOR_CYCLE_TIME_USECS, Motor
from pole import Pole, POLE_LENGTH_MM, POLE_STEPS_PER_MM, M2_HOMED_STATE_DIRECTORY, M2_HOMED_STATE_FILE

# constants, universal
USECS_PER_SEC = 1000000

# constants, determined by hardware
DAC_GAIN_1X = 0b00000000
DAC_GAIN_2X = 0b10000000

# constants, user configurable
M2_CONFIG_FILE = '/lco/etc/m2.conf'
M2_FAN_LEVEL_FILE = '/lco/state/fan_level'

# M2 SPI commands
SPI_CMD_READ_ADC = bytearray(b'\x20\x00\x00\x00')
SPI_CMD_GET_FAN_RPM = bytes(b'\x48\x00\x00\x00')
SPI_CMD_SET_FAN_DAC_OUTPUT = 0x44


class PoleStatus:
    __slots__ = 'position', 'negative_limit', 'positive_limit'
    def __init__(self, position: float, negative_limit: bool, positive_limit: bool):
        self.position = position
        self.negative_limit = negative_limit
        self.positive_limit = positive_limit


class M2Status:
    __slots__ = 'focus', 'pitch', 'roll', 'pole', 'pole_left', 'pole_right', 'moving'
    def __init__(
            self, focus: float, pitch: float, roll: float,
            pole: PoleStatus, pole_left: PoleStatus, pole_right: PoleStatus, moving: bool
        ):
        self.focus = focus
        self.pitch = pitch
        self.roll = roll
        self.pole = pole
        self.pole_left = pole_left
        self.pole_right = pole_right
        self.moving = moving


class MotionError(Exception):
    """Indicates the M2 stage failed to move as commanded"""
    pass


class M2:
    """Represents the M2 focus/tilt stage

    Note: an M2 object cannot be instantiated directly.  Use the
    :func:`~m2.M2.get_m2` factory method to get the appropriate M2 object
    """
    __instantiation_key = object()

    def __init__(self, key: object, pmd: PMDAxisInterface, fpga: FPGAInterface):
        if key != M2.__instantiation_key:
            raise TypeError('M2 instantiation prohibited; use factory method get_m2')
        self._pmd = pmd
        self._fpga = fpga
        try:
            with open(M2_CONFIG_FILE, 'rb') as config_file:
                config = json.load(config_file)['m2']
            self._fan_volts = 10 if int(config['fan_volts']) == 10 else 5
            pole_N_motor_drive_current_amps = float(config['pole']['motor_drive_current'])
            pole_N_motor_hold_current_amps = float(config['pole']['motor_hold_current'])
            pole_N_mechanical_zero_offset = round(float(config['pole']['mechanical_zero_offset']) * POLE_STEPS_PER_MM)
            pole_W_motor_drive_current_amps = float(config['pole_left']['motor_drive_current'])
            pole_W_motor_hold_current_amps = float(config['pole_left']['motor_hold_current'])
            pole_W_mechanical_zero_offset = round(float(config['pole_left']['mechanical_zero_offset']) * POLE_STEPS_PER_MM)
            pole_E_motor_drive_current_amps = float(config['pole_right']['motor_drive_current'])
            pole_E_motor_hold_current_amps = float(config['pole_right']['motor_hold_current'])
            pole_E_mechanical_zero_offset = round(float(config['pole_right']['mechanical_zero_offset']) * POLE_STEPS_PER_MM)
            software_limits = config['software_limits']
            self._negative_limit = float(software_limits['negative_limit'])
            self._positive_limit = float(software_limits['positive_limit'])
            self._maximum_tilt = float(software_limits['maximum_tilt'])
        except FileNotFoundError:
            self._fan_volts = 5
            pole_N_motor_drive_current_amps = pole_W_motor_drive_current_amps = pole_E_motor_drive_current_amps = 1.0
            pole_N_motor_hold_current_amps = pole_W_motor_hold_current_amps = pole_E_motor_hold_current_amps = 0.1
            pole_N_mechanical_zero_offset = pole_W_mechanical_zero_offset = pole_E_mechanical_zero_offset = 0
            self._negative_limit = -POLE_LENGTH_MM / 2
            self._positive_limit = POLE_LENGTH_MM / 2
            self._maximum_tilt = 14240.0
            with open(M2_CONFIG_FILE, 'w') as config_file:
                config_file.write(json.dumps(
                    {'m2': {
                        'fan_volts': 5,
                        'pole': {
                            'motor_drive_current': pole_N_motor_drive_current_amps,
                            'motor_hold_current': pole_N_motor_hold_current_amps,
                            'mechanical_zero_offset': pole_N_mechanical_zero_offset / POLE_STEPS_PER_MM
                        },
                        'pole_left': {
                            'motor_drive_current': pole_W_motor_drive_current_amps,
                            'motor_hold_current': pole_W_motor_hold_current_amps,
                            'mechanical_zero_offset': pole_W_mechanical_zero_offset / POLE_STEPS_PER_MM
                        },
                        'pole_right': {
                            'motor_drive_current': pole_E_motor_drive_current_amps,
                            'motor_hold_current': pole_E_motor_hold_current_amps,
                            'mechanical_zero_offset': pole_E_mechanical_zero_offset / POLE_STEPS_PER_MM
                        },
                        'software_limits': {
                            'negative_limit': self._negative_limit,
                            'positive_limit': self._positive_limit,
                            'maximum_tilt': self._maximum_tilt
                        }
                    }}, indent = 4
                ))
        self._poleN, self._poleW, self._poleE = (
            Pole(pmd, PMDAxis(0), pole_N_motor_drive_current_amps, pole_N_motor_hold_current_amps, pole_N_mechanical_zero_offset),
            Pole(pmd, PMDAxis(1), pole_W_motor_drive_current_amps, pole_W_motor_hold_current_amps, pole_W_mechanical_zero_offset),
            Pole(pmd, PMDAxis(2), pole_E_motor_drive_current_amps, pole_E_motor_hold_current_amps, pole_E_mechanical_zero_offset)
        )
        # Make sure directory for tracking homed state exists
        Path(M2_HOMED_STATE_DIRECTORY).mkdir(parents=True, exist_ok=True)
        # Restore fan level
        try:
            with open(M2_FAN_LEVEL_FILE, 'r') as state_file:
                self._fan_level = float(state_file.readline())
        except FileNotFoundError:
            self._fan_level = 1.0
        self._set_fan_level()


    @classmethod
    def get_m2(cls, pmd: PMDAxisInterface, fpga: FPGAInterface) -> M2:
        """Retrieves the M2 object

        :param pmd: reference to an initialized PMDAxisInterface object
        :param fpga: reference to an initialized FPGAInterface object
        :return: reference to a new M2 object
        """
        return M2(cls.__instantiation_key, pmd, fpga)

    def _exceeds_software_limits(self, stepsN: float, stepsW: float, stepsE: float):
        """Returns an error message if the specified pole positions would exceeed the
           configured software limits

           :param stepsN: proposed 'pole' (aka self._poleN) position in steps
           :param stepsW: proposed 'pole_left' (aka self._poleW) position in steps
           :param stepsE: proposed 'pole_right' (aka self._poleE) position in steps
           :return: appropriate error message string if limit is exceeded, otherwise None
        """
        focus = (stepsN + stepsW + stepsE) / (3 * POLE_STEPS_PER_MM)
        if focus < self._negative_limit:
            return 'attempt to move exceeds negative software limit'
        if focus > self._positive_limit:
            return 'attempt to move exceeds positive software limit'
        pitch = 9.40989 * (stepsN - 0.5 * stepsW - 0.5 * stepsE)
        roll = 8.14922 * (stepsW - stepsE)
        if abs(pitch) > self._maximum_tilt or abs(roll) > self._maximum_tilt:
            return 'attempt to move exceeds software maximum tilt limit'
        return None

    def _change_pole_position(self, pole: Pole, position: float)-> typing.Tuple[bool, str]:
        """Causes the specified M2 stage pole to start moving to the specified position

        :param pole: pole to move
        :param position: position to move to in millimeters
        :return: False if M2 stage pole is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        delta = position - (pole.position / POLE_STEPS_PER_MM)
        if pole.at_negative_limit and delta < 0:
            return False, 'attempt to move into negative limit'
        if pole.at_positive_limit and delta > 0:
            return False, 'attempt to move into positive limit'
        pmd = self._pmd
        with pmd.lock:
            pmd.SetBreakpoint(pole.axis, PMDBreakpoint.BREAKPOINT1, pole.axis, PMDAction.NONE, PMDTrigger.NONE)
        pole.change_position(round(position * POLE_STEPS_PER_MM))
        return True, ''

    def _set_fan_level(self) -> None:
        """Adjusts output voltage of DAC controlling fan speed based on current value
           of _fan_level parameter
        """
        gain = DAC_GAIN_2X if self._fan_volts == 10 else DAC_GAIN_1X
        output = round(4096.0 * self._fan_level)
        if output > 4095:
            output = 4095
        fpga = self._fpga
        with fpga.lock:
            fpga.xfer([SPI_CMD_SET_FAN_DAC_OUTPUT, gain | output >> 8, output & 0xff])

    def _save_fan_level(self) -> None:
        """Saves current value of _fan_level parameter to a file
        """
        try:
            with open(M2_FAN_LEVEL_FILE, 'r') as state_file:
                fan_level = float(state_file.readline())
        except FileNotFoundError:
            fan_level = None
        if fan_level != self._fan_level:
            with open(M2_FAN_LEVEL_FILE, 'w') as state_file:
                state_file.write(f'{self._fan_level:0.3f}\n')

    def get_software_limits(self) -> typing.Tuple[float, float, float]:
        return self._negative_limit, self._positive_limit, self._maximum_tilt

    def get_focus(self) -> float:
        """Returns focus position of M2 stage

        :return: focus position in millimeters
        """
        stepsN, stepsW, stepsE = self._poleN.position, self._poleW.position, self._poleE.position
        return (stepsN + stepsW + stepsE) / (3 * POLE_STEPS_PER_MM)

    def get_pitch(self) -> float:
        """Returns pitch of M2 stage

        :return: pitch in arcseconds
        """
        stepsN, stepsW, stepsE = self._poleN.position, self._poleW.position, self._poleE.position
        return 9.40989 * (stepsN - 0.5 * stepsW - 0.5 * stepsE)

    def get_roll(self) -> float:
        """Returns roll of M2 stage

        :return: roll in arcseconds
        """
        stepsW, stepsE = self._poleW.position, self._poleE.position
        return 8.14922 * (stepsW - stepsE)

    def get_position(self) -> typing.Tuple[float, float, float, bool, bool]:
        """Returns position of M2 stage

        :return: focus position in millimeters and pitch and roll in arcseconds,
                 True if M2 stage is at the negative limit, True if M2 stage is at the
                 positive limit
        """
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        stepsN, stepsW, stepsE = poleN.position, poleW.position, poleE.position
        focus = (stepsN + stepsW + stepsE) / (3 * POLE_STEPS_PER_MM)
        pitch = 9.40989 * (stepsN - 0.5 * stepsW - 0.5 * stepsE)
        roll = 8.14922 * (stepsW - stepsE)
        at_negative_limit = poleN.at_negative_limit or poleW.at_negative_limit or poleE.at_negative_limit
        at_positive_limit = poleN.at_positive_limit or poleW.at_positive_limit or poleE.at_positive_limit
        return focus, pitch, roll, at_negative_limit, at_positive_limit

    def get_moving(self) -> bool:
        """Returns True if M2 stage is currently moving

        :return: True if M2 stage is currently moving
        """
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        return poleN.is_moving or poleW.is_moving or poleE.is_moving

    def get_homed(self) -> bool:
        """Returns True if M2 stage is currently homing or has been successfully homed

        :return: True if M2 stage is currently  homing or has been successfully homed
        """
        return Path(M2_HOMED_STATE_FILE).exists()

    def get_pole_limits(self) -> typing.Tuple[float, float, float, float, float, float]:
        """Returns hard limits of M2 stage poles as measured during the homing process

        :return: positions in millimeters of negative and positive hard limits
                 for each of poleN, poleW and poleE respectively
        """
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        return (
            poleN.negative_limit / POLE_STEPS_PER_MM, poleN.positive_limit / POLE_STEPS_PER_MM,
            poleW.negative_limit / POLE_STEPS_PER_MM, poleW.positive_limit / POLE_STEPS_PER_MM,
            poleE.negative_limit / POLE_STEPS_PER_MM, poleE.positive_limit / POLE_STEPS_PER_MM
        )

    def get_m2_status(self) -> M2Status:
        """Returns status of M2 stage

        :return: focus position in millimeters and pitch and roll in arcseconds;
                 position and limit stats for each of poleN, poleW and poleE respectively,
                 True if M2 stage if currently moving
        """
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        stepsN, stepsW, stepsE = poleN.position, poleW.position, poleE.position
        moving = poleN.is_moving or poleW.is_moving or poleE.is_moving
        focus = (stepsN + stepsW + stepsE) / (3 * POLE_STEPS_PER_MM)
        pitch = 9.40989 * (stepsN - 0.5 * stepsW - 0.5 * stepsE)
        roll = 8.14922 * (stepsW - stepsE)
        pole = PoleStatus(stepsN / POLE_STEPS_PER_MM, poleN.at_negative_limit, poleN.at_positive_limit)
        pole_left = PoleStatus(stepsW / POLE_STEPS_PER_MM, poleW.at_negative_limit, poleW.at_positive_limit)
        pole_right = PoleStatus(stepsE / POLE_STEPS_PER_MM, poleE.at_negative_limit, poleE.at_positive_limit)
        return M2Status(focus, pitch, roll, pole, pole_left, pole_right, moving)

    def get_config(self) -> dict:
        """Returns M2 hardware configuration

        :return: dictionary containing M2 hardware configuration
        """
        with open(M2_CONFIG_FILE, 'rb') as config_file:
            config = json.load(config_file)
        return config

    def home(self) -> bool:
        """Causes M2 stage to start moving to its home position

        :return: False if M2 stage is already busy moving, otherwise True
        """
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        if poleN.is_moving or poleW.is_moving or poleE.is_moving:
            return False
        with open(M2_HOMED_STATE_FILE, 'w') as homed_file:
            homed_file.write('homed')
        breakpoint = PMDBreakpoint.BREAKPOINT1
        pmd = self._pmd
        with pmd.lock:
            pmd.SetBreakpoint(poleN.axis, breakpoint, poleE.axis, PMDAction.NONE, PMDTrigger.NONE)
            pmd.SetBreakpoint(poleW.axis, breakpoint, poleN.axis, PMDAction.NONE, PMDTrigger.NONE)
            pmd.SetBreakpoint(poleE.axis, breakpoint, poleW.axis, PMDAction.NONE, PMDTrigger.NONE)
        poleN.home()
        poleW.home()
        poleE.home()
        return True

    def change_focus(self, position: float) -> typing.Tuple[bool, str]:
        """Causes M2 stage to start moving to the specified focus position

        :param position: focus position to move to in millimeters
        :return: False if M2 stage is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        if poleN.is_moving or poleW.is_moving or poleE.is_moving:
            return False, 'mechanism is currently in motion'
        stepsN, stepsW, stepsE = poleN.position, poleW.position, poleE.position
        focus = (stepsN + stepsW + stepsE) / (3 * POLE_STEPS_PER_MM)
        delta = round((position - focus) * POLE_STEPS_PER_MM)
        if delta == 0:
            return True, ''
        at_positive_limit = poleN.at_positive_limit or poleW.at_positive_limit or poleE.at_positive_limit
        at_negative_limit = poleN.at_negative_limit or poleW.at_negative_limit or poleE.at_negative_limit
        if at_negative_limit and delta < 0:
            return False, 'attempt to move into negative limit'
        if at_positive_limit and delta > 0:
            return False, 'attempt to move into positive limit'
        breakpoint_bitmask = PMDEventStatus.NEGATIVE_LIMIT | PMDEventStatus.POSITIVE_LIMIT | PMDEventStatus.BREAKPOINT1
        breakpoint_value = (breakpoint_bitmask.value << 16) | breakpoint_bitmask.value
        breakpoint = PMDBreakpoint.BREAKPOINT1
        pmd = self._pmd
        with pmd.lock:
            pmd.SetBreakpointValue(poleN.axis, breakpoint, breakpoint_value)
            pmd.SetBreakpointValue(poleW.axis, breakpoint, breakpoint_value)
            pmd.SetBreakpointValue(poleE.axis, breakpoint, breakpoint_value)
            pmd.SetBreakpoint(poleN.axis, breakpoint, poleE.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
            pmd.SetBreakpoint(poleW.axis, breakpoint, poleN.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
            pmd.SetBreakpoint(poleE.axis, breakpoint, poleW.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        poleN.change_position(stepsN + delta)
        poleW.change_position(stepsW + delta)
        poleE.change_position(stepsE + delta)
        return True, ''

    def change_pitch(self, arcsecs: float) -> typing.Tuple[bool, str]:
        """Causes M2 stage to start moving to the specified pitch position

        :param arcsecs: pitch position to move to
        :return: False if M2 stage is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        if poleN.is_moving or poleW.is_moving or poleE.is_moving:
            return False, 'mechanism is currently in motion'
        stepsN, stepsW, stepsE = poleN.position, poleW.position, poleE.position
        pitch = 9.40989 * (stepsN - 0.5 * stepsW - 0.5 * stepsE)
        delta = arcsecs - pitch
        deltaN = round(0.07085 * delta)
        deltaW = deltaE = round(-0.03542 * delta)
        if poleN.at_negative_limit and deltaN < 0:
            return False, 'attempt to move into negative limit'
        if poleN.at_positive_limit and deltaN > 0:
            return False, 'attempt to move into positive limit'
        if poleW.at_negative_limit and deltaW < 0:
            return False, 'attempt to move into negative limit'
        if poleW.at_positive_limit and deltaW > 0:
            return False, 'attempt to move into positive limit'
        if poleE.at_negative_limit and deltaE < 0:
            return False, 'attempt to move into negative limit'
        if poleE.at_positive_limit and deltaE > 0:
            return False, 'attempt to move into positive limit'
        breakpoint_bitmask = PMDEventStatus.NEGATIVE_LIMIT | PMDEventStatus.POSITIVE_LIMIT | PMDEventStatus.BREAKPOINT1
        breakpoint_value = (breakpoint_bitmask.value << 16) | breakpoint_bitmask.value
        breakpoint = PMDBreakpoint.BREAKPOINT1
        pmd = self._pmd
        with pmd.lock:
            pmd.SetBreakpointValue(poleN.axis, breakpoint, breakpoint_value)
            pmd.SetBreakpointValue(poleW.axis, breakpoint, breakpoint_value)
            pmd.SetBreakpointValue(poleE.axis, breakpoint, breakpoint_value)
            pmd.SetBreakpoint(poleN.axis, breakpoint, poleE.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
            pmd.SetBreakpoint(poleW.axis, breakpoint, poleN.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
            pmd.SetBreakpoint(poleE.axis, breakpoint, poleW.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        poleN.change_position(stepsN + deltaN)
        poleW.change_position(stepsW + deltaW)
        poleE.change_position(stepsE + deltaE)
        return True, ''

    def change_roll(self, arcsecs: float)-> typing.Tuple[bool, str]:
        """Causes M2 stage to start moving to the specified roll position

        :param arcsecs: roll position to move to
        :return: False if M2 stage is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        if poleN.is_moving or poleW.is_moving or poleE.is_moving:
            return False, 'mechanism is currently in motion'
        stepsW, stepsE = poleW.position, poleE.position
        roll = 8.14922 * (stepsW - stepsE)
        delta = arcsecs - roll
        deltaW = round(0.06136 * delta)
        deltaE = round(-0.06136 * delta)
        if poleW.at_negative_limit and deltaW < 0:
            return False, 'attempt to move into negative limit'
        if poleW.at_positive_limit and deltaW > 0:
            return False, 'attempt to move into positive limit'
        if poleE.at_negative_limit and deltaE < 0:
            return False, 'attempt to move into negative limit'
        if poleE.at_positive_limit and deltaE > 0:
            return False, 'attempt to move into positive limit'
        breakpoint_bitmask = PMDEventStatus.NEGATIVE_LIMIT | PMDEventStatus.POSITIVE_LIMIT | PMDEventStatus.BREAKPOINT1
        breakpoint_value = (breakpoint_bitmask.value << 16) | breakpoint_bitmask.value
        breakpoint = PMDBreakpoint.BREAKPOINT1
        pmd = self._pmd
        with pmd.lock:
            pmd.SetBreakpointValue(poleW.axis, breakpoint, breakpoint_value)
            pmd.SetBreakpointValue(poleE.axis, breakpoint, breakpoint_value)
            pmd.SetBreakpoint(poleW.axis, breakpoint, poleE.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
            pmd.SetBreakpoint(poleE.axis, breakpoint, poleW.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        poleW.change_position(stepsW + deltaW)
        poleE.change_position(stepsE + deltaE)
        return True, ''

    def get_pole_position(self) -> typing.Tuple[float, bool, bool]:
        """Returns position of 'pole' (aka self._poleN)

        :return: position in millimeters, True if pole is at the negative limit, True if pole is at the
                 positive limit
        """
        poleN = self._poleN
        return poleN.position / POLE_STEPS_PER_MM, poleN.at_negative_limit, poleN.at_positive_limit

    def change_pole_position(self, position: float)-> typing.Tuple[bool, str]:
        """Causes 'pole' (aka self._poleN) to start moving to the specified position

        :param position: position to move to in millimeters
        :return: False if an M2 stage pole is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        errmsg = self._exceeds_software_limits(round(position * POLE_STEPS_PER_MM), self._poleW.position, self._poleE.position)
        if errmsg:
            return False, errmsg
        return self._change_pole_position(self._poleN, position)

    def get_pole_left_position(self) -> typing.Tuple[float, bool, bool]:
        """Returns position of 'pole_left' (aka self._poleW)

        :return: position in millimeters, True if pole is at the negative limit, True if pole is at the
                 positive limit
        """
        poleW = self._poleW
        return poleW.position / POLE_STEPS_PER_MM, poleW.at_negative_limit, poleW.at_positive_limit

    def change_pole_left_position(self, position: float)-> typing.Tuple[bool, str]:
        """Causes 'pole_left' (aka self._poleW) to start moving to the specified position

        :param position: position to move to in millimeters
        :return: False if an M2 stage pole is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        errmsg = self._exceeds_software_limits(self._poleN.position, round(position * POLE_STEPS_PER_MM), self._poleE.position)
        if errmsg:
            return False, errmsg
        return self._change_pole_position(self._poleW, position)

    def get_pole_right_position(self) -> typing.Tuple[float, bool, bool]:
        """Returns position of 'pole_right' (aka self._poleE)

        :return: position in millimeters, True if pole is at the negative limit, True if pole is at the
                 positive limit
        """
        poleE = self._poleE
        return poleE.position / POLE_STEPS_PER_MM, poleE.at_negative_limit, poleE.at_positive_limit

    def change_pole_right_position(self, position: float)-> typing.Tuple[bool, str]:
        """Causes 'pole_right' (aka self._poleE) to start moving to the specified position

        :param position: position to move to in millimeters
        :return: False if an M2 stage pole is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        errmsg = self._exceeds_software_limits(self._poleN.position, self._poleW.position, round(position * POLE_STEPS_PER_MM))
        if errmsg:
            return False, errmsg
        return self._change_pole_position(self._poleE, position)

    def stop(self) -> None:
        """Causes the M2 stage to immediately stop moving
        """
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        poleN.stop()
        poleW.stop()
        poleE.stop()

    def get_temperatures(self) -> typing.Tuple[float, float, float, float, float]:
        """Return current M2 temperature sensor readings

        :return: IR1, IR2, IR3, mainboard, OTA truss node and mid truss temperatures in degrees Celcius
        """
        fpga = self._fpga
        with fpga.lock:
            SPI_CMD_READ_ADC[0] = 0x20
            response = fpga.xfer(SPI_CMD_READ_ADC)
            value = int.from_bytes(response[-2:], 'big')
            ir1_degc = ((5.0 * value) / 0xffff - 2.000481) * 14.871657595
            SPI_CMD_READ_ADC[0] = 0x21
            response = fpga.xfer(SPI_CMD_READ_ADC)
            value = int.from_bytes(response[-2:], 'big')
            ir2_degc = ((5.0 * value) / 0xffff - 2.000481) * 14.871657595
            SPI_CMD_READ_ADC[0] = 0x22
            response = fpga.xfer(SPI_CMD_READ_ADC)
            value = int.from_bytes(response[-2:], 'big')
            ir3_degc = ((5.0 * value) / 0xffff - 2.000481) * 14.871657595
            SPI_CMD_READ_ADC[0] = 0x23
            response = fpga.xfer(SPI_CMD_READ_ADC)
            value = int.from_bytes(response[-2:], 'big')
            board_degc = (500.0 * value) / 0xffff - 273.15
            SPI_CMD_READ_ADC[0] = 0x24
            response = fpga.xfer(SPI_CMD_READ_ADC)
            value = int.from_bytes(response[-2:], 'big')
            ota_truss_node_degc = (500.0 * value) / 0xffff - 273.15
            SPI_CMD_READ_ADC[0] = 0x25
            response = fpga.xfer(SPI_CMD_READ_ADC)
            value = int.from_bytes(response[-2:], 'big')
            ots_mid_truss_degc = (500.0 * value) / 0xffff - 273.15
        return ir1_degc, ir2_degc, ir3_degc, board_degc, ota_truss_node_degc, ots_mid_truss_degc

    def get_fan_rpm(self) -> int:
        """Return fan speed

        :return: fan speed in revolutions per minute
        """
        fpga = self._fpga
        with fpga.lock:
            response = fpga.xfer(SPI_CMD_GET_FAN_RPM)
        return int.from_bytes(response[-2:], 'big')

    def get_fan_level(self) -> float:
        """Return current fan level setting

        :return:  fan level setting in range 0.0 - 1.0
        """
        return self._fan_level

    def set_fan_level(self, fan_level: float) -> None:
        """Sets the fan level

        :param fan_level: fan level setting in range 0.0 - 1.0
        """
        self._fan_level = fan_level
        self._set_fan_level()
        self._save_fan_level()

