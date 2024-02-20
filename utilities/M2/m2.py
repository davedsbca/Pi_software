import json
import time
import typing

from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *
from motor import MOTOR_CYCLE_TIME_USECS, Motor
from pole import Pole, POLE_LENGTH_MM, POLE_STEPS_PER_MM

# constants, universal
USECS_PER_SEC = 1000000

# constants, determined by hardware

# constants, user configurable
M2_CONFIG_FILE = 'm2.conf'

class MotionError(Exception):
    """Indicates the M2 stage failed to move as commanded"""
    pass


class M2:
    """Represents the M2 focus/tilt stage
    """
    _pmd = None

    def __init__(self):
        pmd = self.__class__._pmd = PMDAxisInterface()
        pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)
        try:
            with open(M2_CONFIG_FILE, 'rb') as config_file:
                config = json.load(config_file)
            pole_N_motor_drive_current_amps = float(config['pole']['motor_drive_current'])
            pole_N_motor_hold_current_amps = float(config['pole']['motor_hold_current'])
            pole_N_mechanical_zero_offset = round(float(config['pole']['mechanical_zero_offset']) * POLE_STEPS_PER_MM)
            pole_W_motor_drive_current_amps = float(config['pole_left']['motor_drive_current'])
            pole_W_motor_hold_current_amps = float(config['pole_left']['motor_hold_current'])
            pole_W_mechanical_zero_offset = round(float(config['pole_left']['mechanical_zero_offset']) * POLE_STEPS_PER_MM)
            pole_E_motor_drive_current_amps = float(config['pole_right']['motor_drive_current'])
            pole_E_motor_hold_current_amps = float(config['pole_right']['motor_hold_current'])
            pole_E_mechanical_zero_offset = round(float(config['pole_right']['mechanical_zero_offset']) * POLE_STEPS_PER_MM)
        except FileNotFoundError:
            pole_N_motor_drive_current_amps = pole_W_motor_drive_current_amps = pole_E_motor_drive_current_amps = 1.0
            pole_N_motor_hold_current_amps = pole_W_motor_hold_current_amps = pole_E_motor_hold_current_amps = 0.1
            pole_N_mechanical_zero_offset = pole_W_mechanical_zero_offset = pole_E_mechanical_zero_offset = 0
            with open(M2_CONFIG_FILE, 'w') as config_file:
                config_file.write(json.dumps(
                    {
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
                        }
                    }, indent = 4
                ))
        self._poleN, self._poleW, self._poleE = (
            Pole(pmd, PMDAxis(0), pole_N_motor_drive_current_amps, pole_N_motor_hold_current_amps, pole_N_mechanical_zero_offset),
            Pole(pmd, PMDAxis(1), pole_W_motor_drive_current_amps, pole_W_motor_hold_current_amps, pole_W_mechanical_zero_offset),
            Pole(pmd, PMDAxis(2), pole_E_motor_drive_current_amps, pole_E_motor_hold_current_amps, pole_E_mechanical_zero_offset)
        )

    def get_poles(self) -> typing.Tuple[Pole, Pole, Pole]:
        return self._poleN, self._poleW, self._poleE

    def get_position(self) -> typing.Tuple[float, float, float, bool, bool]:
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        stepsN, stepsW, stepsE = poleN.position, poleW.position, poleE.position
        focus = (stepsN + stepsW + stepsE) / (3 * POLE_STEPS_PER_MM)
        pitch = 9.40989 * (stepsN - 0.5 * stepsW - 0.5 * stepsE)
        roll = 8.14922 * (stepsW - stepsE)
        at_positive_limit = poleN.at_positive_limit or poleW.at_positive_limit or poleE.at_positive_limit
        at_negative_limit = poleN.at_negative_limit or poleW.at_negative_limit or poleE.at_negative_limit
        return focus, pitch, roll, at_positive_limit, at_negative_limit

    def home(self) -> None:
        """Moves M2 stage to the home position

        :raises MotionError: if M2 stage fails to move to the home position
        """
        self._poleN.home()
        self._poleW.home()
        self._poleE.home()
        while self._poleN.is_moving or self._poleW.is_moving or self._poleE.is_moving:
            time.sleep(0.1)

    def change_focus(self, position: float) -> None:
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        stepsN, stepsW, stepsE = poleN.position, poleW.position, poleE.position
        focus = (stepsN + stepsW + stepsE) / (3 * POLE_STEPS_PER_MM)
        delta = round((focus - position) * POLE_STEPS_PER_MM)
        if delta == 0:
            return
        at_positive_limit = poleN.at_positive_limit or poleW.at_positive_limit or poleE.at_positive_limit
        at_negative_limit = poleN.at_negative_limit or poleW.at_negative_limit or poleE.at_negative_limit
        if at_negative_limit and delta < 0:
            raise MotionError('attempt to move into negative limit')
        if at_positive_limit and delta > 0:
            raise MotionError('attempt to move into positive limit')
        breakpoint_bitmask = PMDEventStatus.NEGATIVE_LIMIT | PMDEventStatus.POSITIVE_LIMIT | PMDEventStatus.BREAKPOINT1
        breakpoint_value = (breakpoint_bitmask << 16) | breakpoint_bitmask
        breakpoint = PMDBreakpoint.BREAKPOINT1
        pmd = self.__class__._pmd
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
        while poleN.is_moving or poleW.is_moving or poleE.is_moving:
            time.sleep(0.1)
        with pmd.lock:
            pmd.SetBreakpoint(poleN.axis, breakpoint, poleE.axis, PMDAction.NONE, PMDTrigger.NONE)
            pmd.SetBreakpoint(poleW.axis, breakpoint, poleN.axis, PMDAction.NONE, PMDTrigger.NONE)
            pmd.SetBreakpoint(poleE.axis, breakpoint, poleW.axis, PMDAction.NONE, PMDTrigger.NONE)

    def change_pitch(self, arcsecs: float) -> None:
        poleN, poleW, poleE = self._poleN, self._poleW, self._poleE
        stepsN, stepsW, stepsE = poleN.position, poleW.position, poleE.position
        pitch = 9.40989 * (stepsN - 0.5 * stepsW - 0.5 * stepsE)
        delta = pitch - arcsecs
        deltaN = round(0.07085 * delta)
        deltaW = deltaE = round(-0.03542 * delta)
        if poleN.at_negative_limit and deltaN < 0:
            raise MotionError('attempt to move into negative limit')
        if poleN.at_positive_limit and deltaN > 0:
            raise MotionError('attempt to move into positive limit')
        if poleW.at_negative_limit and deltaW < 0:
            raise MotionError('attempt to move into negative limit')
        if poleW.at_positive_limit and deltaW > 0:
            raise MotionError('attempt to move into positive limit')
        if poleE.at_negative_limit and deltaE < 0:
            raise MotionError('attempt to move into negative limit')
        if poleE.at_positive_limit and deltaE > 0:
            raise MotionError('attempt to move into positive limit')
        breakpoint_bitmask = PMDEventStatus.NEGATIVE_LIMIT | PMDEventStatus.POSITIVE_LIMIT | PMDEventStatus.BREAKPOINT1
        breakpoint_value = (breakpoint_bitmask << 16) | breakpoint_bitmask
        breakpoint = PMDBreakpoint.BREAKPOINT1
        pmd = self.__class__._pmd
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
        while poleN.is_moving or poleW.is_moving or poleE.is_moving:
            time.sleep(0.1)
        with pmd.lock:
            pmd.SetBreakpoint(poleN.axis, breakpoint, poleE.axis, PMDAction.NONE, PMDTrigger.NONE)
            pmd.SetBreakpoint(poleW.axis, breakpoint, poleN.axis, PMDAction.NONE, PMDTrigger.NONE)
            pmd.SetBreakpoint(poleE.axis, breakpoint, poleW.axis, PMDAction.NONE, PMDTrigger.NONE)

    def change_roll(self, arcsecs: float)-> None:
        poleW, poleE = self._poleW, self._poleE
        stepsW, stepsE = poleW.position, poleE.position
        roll = 8.14922 * (stepsW - stepsE)
        delta = roll - arcsecs
        deltaW = round(0.06136 * delta)
        deltaE = round(-0.06136 * delta)
        if poleW.at_negative_limit and deltaW < 0:
            raise MotionError('attempt to move into negative limit')
        if poleW.at_positive_limit and deltaW > 0:
            raise MotionError('attempt to move into positive limit')
        if poleE.at_negative_limit and deltaE < 0:
            raise MotionError('attempt to move into negative limit')
        if poleE.at_positive_limit and deltaE > 0:
            raise MotionError('attempt to move into positive limit')
        breakpoint_bitmask = PMDEventStatus.NEGATIVE_LIMIT | PMDEventStatus.POSITIVE_LIMIT | PMDEventStatus.BREAKPOINT1
        breakpoint_value = (breakpoint_bitmask << 16) | breakpoint_bitmask
        breakpoint = PMDBreakpoint.BREAKPOINT1
        pmd = self.__class__._pmd
        with pmd.lock:
            pmd.SetBreakpointValue(poleW.axis, breakpoint, breakpoint_value)
            pmd.SetBreakpointValue(poleE.axis, breakpoint, breakpoint_value)
            pmd.SetBreakpoint(poleW.axis, breakpoint, poleE.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
            pmd.SetBreakpoint(poleE.axis, breakpoint, poleW.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        poleW.change_position(stepsW + deltaW)
        poleE.change_position(stepsE + deltaE)
        while poleW.is_moving or poleE.is_moving:
            time.sleep(0.1)
        with pmd.lock:
            pmd.SetBreakpoint(poleW.axis, breakpoint, poleE.axis, PMDAction.NONE, PMDTrigger.NONE)
            pmd.SetBreakpoint(poleE.axis, breakpoint, poleW.axis, PMDAction.NONE, PMDTrigger.NONE)
