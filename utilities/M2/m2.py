from __future__ import annotations
import json
from pathlib import Path
import subprocess
import sys
import time
import typing

from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *
from pole import Pole, POLE_LENGTH_MM, POLE_USTEPS_PER_MM, POLE_MOTOR_STOP_TIME_SECS, POLE_MOTOR_SETTLE_TIME_SECS
from motor import MOTOR_ENABLE_TIME_SECS

# constants, universal
USECS_PER_SEC = 1000000
ARCSECS_PER_RADIAN = 206264.806247

# constants, determined by hardware
M2_PITCH_LENGTH_MM = 87.0
M2_ROLL_LENGTH_MM = 100.46
M2_FOCUS_OFFSET_MM = 58.0  # offset of center of focus from Pole (Pole N)

# constants, user configurable
M2_CONFIG_FILE = 'm2.conf'
M2_HOMED_STATE_DIRECTORY = '.'
M2_HOMED_STATE_FILE = M2_HOMED_STATE_DIRECTORY + '/homed'

# constants, calculated
POLE_LENGTH_USTEPS = round(POLE_LENGTH_MM * POLE_USTEPS_PER_MM)
PITCH_ARCSECS_PER_USTEP = ARCSECS_PER_RADIAN / (M2_PITCH_LENGTH_MM * POLE_USTEPS_PER_MM)
ROLL_ARCSECS_PER_USTEP = ARCSECS_PER_RADIAN / (M2_ROLL_LENGTH_MM * POLE_USTEPS_PER_MM)
POLE_USTEPS_PER_PITCH_ARCSEC = M2_FOCUS_OFFSET_MM / (M2_PITCH_LENGTH_MM * PITCH_ARCSECS_PER_USTEP)
POLELR_USTEPS_PER_PITCH_ARCSEC = (M2_PITCH_LENGTH_MM - M2_FOCUS_OFFSET_MM) / (M2_PITCH_LENGTH_MM * PITCH_ARCSECS_PER_USTEP)
POLELR_USTEPS_PER_ROLL_ARCSEC = 0.5 / ROLL_ARCSECS_PER_USTEP


class M2:
    """Represents the M2 focus/tilt stage
    """
    def __init__(self):
        if subprocess.call(['systemctl', 'is-active', '--quiet', 'lco-webapi']) == 0:
            print("\nSorry, you can't run this utility while the lco-webapi service is running!")
            print("Do 'sudo systemctl stop lco-webapi' first.\n")
            sys.exit()
        pmd = self._pmd = PMDAxisInterface()
        pmd.SetupAxisInterface_Serial('/dev/pmd', 115200)
        try:
            with open(M2_CONFIG_FILE, 'rb') as config_file:
                config = json.load(config_file)['m2']
            self._fan_volts = 10 if int(config['fan_volts']) == 10 else 5
            self._focus_tolerance = float(config['focus_tolerance'])
            pole_motor_drive_current_amps = float(config['pole']['motor_drive_current'])
            pole_motor_hold_current_amps = float(config['pole']['motor_hold_current'])
            pole_mechanical_zero_offset = round(float(config['pole']['mechanical_zero_offset']) * POLE_USTEPS_PER_MM)
            poleL_motor_drive_current_amps = float(config['pole_left']['motor_drive_current'])
            poleL_motor_hold_current_amps = float(config['pole_left']['motor_hold_current'])
            poleL_mechanical_zero_offset = round(float(config['pole_left']['mechanical_zero_offset']) * POLE_USTEPS_PER_MM)
            poleR_motor_drive_current_amps = float(config['pole_right']['motor_drive_current'])
            poleR_motor_hold_current_amps = float(config['pole_right']['motor_hold_current'])
            poleR_mechanical_zero_offset = round(float(config['pole_right']['mechanical_zero_offset']) * POLE_USTEPS_PER_MM)
        except FileNotFoundError:
            self._fan_volts = 5
            self._focus_tolerance = 0.001
            pole_motor_drive_current_amps = poleL_motor_drive_current_amps = poleR_motor_drive_current_amps = 1.0
            pole_motor_hold_current_amps = poleL_motor_hold_current_amps = poleR_motor_hold_current_amps = 0.1
            pole_mechanical_zero_offset = poleL_mechanical_zero_offset = poleR_mechanical_zero_offset = 0
            with open(M2_CONFIG_FILE, 'w') as config_file:
                config_file.write(json.dumps(
                    {'m2': {
                        'fan_volts': 5,
                        'focus_tolerance': 0.001,
                        'pole': {
                            'motor_drive_current': pole_motor_drive_current_amps,
                            'motor_hold_current': pole_motor_hold_current_amps,
                            'mechanical_zero_offset': pole_mechanical_zero_offset / POLE_USTEPS_PER_MM
                        },
                        'pole_left': {
                            'motor_drive_current': poleL_motor_drive_current_amps,
                            'motor_hold_current': poleL_motor_hold_current_amps,
                            'mechanical_zero_offset': poleL_mechanical_zero_offset / POLE_USTEPS_PER_MM
                        },
                        'pole_right': {
                            'motor_drive_current': poleR_motor_drive_current_amps,
                            'motor_hold_current': poleR_motor_hold_current_amps,
                            'mechanical_zero_offset': poleR_mechanical_zero_offset / POLE_USTEPS_PER_MM
                        },
                        'software_limits': {
                            'negative_limit': -POLE_LENGTH_MM / 2,
                            'positive_limit': POLE_LENGTH_MM / 2,
                            'maximum_tilt': 14240.0
                        }
                    }}, indent = 4
                ))
        self._poles = self._pole, self._poleL, self._poleR = (
            Pole(pmd, PMDAxis(0), pole_motor_drive_current_amps, pole_motor_hold_current_amps, pole_mechanical_zero_offset),
            Pole(pmd, PMDAxis(1), poleL_motor_drive_current_amps, poleL_motor_hold_current_amps, poleL_mechanical_zero_offset),
            Pole(pmd, PMDAxis(2), poleR_motor_drive_current_amps, poleR_motor_hold_current_amps, poleR_mechanical_zero_offset)
        )
        self._axes = self._pole.axis, self._poleL.axis, self._poleR.axis

    def _wait_for_motion_complete(self) -> None:
        """Polls motion controller until commanded move is complete, applies
            hold current and waits for motors to settle
        """
        pmd = self._pmd
        time.sleep(MOTOR_ENABLE_TIME_SECS) # minimum time required to allow motors to fully energize
        pmd.MultiUpdate(PMDAxisMask.AXIS1 | PMDAxisMask.AXIS2 | PMDAxisMask.AXIS3)
        for axis in self._axes:
            status = pmd.GetActivityStatus(axis)
            while status.in_motion:
                time.sleep(0.1)
                status = pmd.GetActivityStatus(axis)
        time.sleep(POLE_MOTOR_STOP_TIME_SECS)
        for pole in self._poles:
            pole.hold_position()
        time.sleep(POLE_MOTOR_SETTLE_TIME_SECS)

    def get_poles(self) -> typing.Tuple[Pole, Pole, Pole]:
        return self._pole, self._poleL, self._poleR

    def get_position(self) -> typing.Tuple[float, float, float, bool, bool]:
        """Returns position of M2 stage

        :return: focus position in millimeters and pitch and roll in arcseconds,
                 True if M2 stage is at the negative limit, True if M2 stage is at the
                 positive limit
        """
        pole, poleL, poleR = self._pole, self._poleL, self._poleR
        steps, stepsL, stepsR = pole.position, poleL.position, poleR.position
        focus = (steps + stepsL + stepsR) / (3 * POLE_USTEPS_PER_MM)
        pitch = PITCH_ARCSECS_PER_USTEP * (steps - 0.5 * stepsL - 0.5 * stepsR)
        roll = ROLL_ARCSECS_PER_USTEP * (stepsR - stepsL)
        at_negative_limit = pole.at_negative_limit or poleL.at_negative_limit or poleR.at_negative_limit
        at_positive_limit = pole.at_positive_limit or poleL.at_positive_limit or poleR.at_positive_limit
        return focus, pitch, roll, at_negative_limit, at_positive_limit

    def get_pole_limits(self) -> typing.Tuple[float, float, float, float, float, float]:
        """Returns hard limits of M2 stage poles as measured during the homing process

        :return: positions in millimeters of negative and positive hard limits
                 for each of poleN, poleW and poleE respectively
        """
        pole, poleL, poleR = self._pole, self._poleL, self._poleR
        return (
            pole.negative_limit / POLE_USTEPS_PER_MM, pole.positive_limit / POLE_USTEPS_PER_MM,
            poleL.negative_limit / POLE_USTEPS_PER_MM, poleL.positive_limit / POLE_USTEPS_PER_MM,
            poleR.negative_limit / POLE_USTEPS_PER_MM, poleR.positive_limit / POLE_USTEPS_PER_MM
        )

    def home(self) -> None:
        """Causes M2 stage to move to its home position
        """
        print(f'Homing M2 stage')
        Path(M2_HOMED_STATE_FILE).unlink(missing_ok=True)
        pole, poleL, poleR = self._pole, self._poleL, self._poleR
        pmd = self._pmd
        pmd.SetBreakpoint(pole.axis, PMDBreakpoint.BREAKPOINT1, poleR.axis, PMDAction.NONE, PMDTrigger.NONE)
        pmd.SetBreakpoint(poleL.axis, PMDBreakpoint.BREAKPOINT1, pole.axis, PMDAction.NONE, PMDTrigger.NONE)
        pmd.SetBreakpoint(poleR.axis, PMDBreakpoint.BREAKPOINT1, poleL.axis, PMDAction.NONE, PMDTrigger.NONE)
        # move poles to positive limits
        pole.position = poleL.position = poleR.position = 0
        moving = False
        if not pole.at_positive_limit:
            print('moving pole to positive limit')
            pole.change_position(POLE_LENGTH_USTEPS)
            moving = True
        if not poleL.at_positive_limit:
            print('moving pole_left to positive limit')
            poleL.change_position(POLE_LENGTH_USTEPS)
            moving = True
        if not poleR.at_positive_limit:
            print('moving pole_right to positive limit')
            poleR.change_position(POLE_LENGTH_USTEPS)
            moving = True
        if moving:
            self._wait_for_motion_complete()
        failed = False
        if not pole.at_positive_limit:
            print('pole failed to reach positive limit')
            failed = True
        if not poleL.at_positive_limit:
            print('pole_left failed to reach positive limit')
            failed = True
        if not poleR.at_positive_limit:
            print('pole_right failed to reach positive limit')
            failed = True
        if failed:
            return
        pole.positive_limit = poleL.positive_limit = poleR.positive_limit = 0
        # move poles to negative limits
        pole.position = poleL.position = poleR.position = 0
        if not pole.at_negative_limit:
            print('moving pole to negative limit')
            pole.change_position(-POLE_LENGTH_USTEPS)
        if not poleL.at_negative_limit:
            print('moving pole_left to negative limit')
            poleL.change_position(-POLE_LENGTH_USTEPS)
        if not poleR.at_negative_limit:
            print('moving pole_right to negative limit')
            poleR.change_position(-POLE_LENGTH_USTEPS)
        self._wait_for_motion_complete()
        failed = False
        if not pole.at_negative_limit:
            print('pole failed to reach negative limit')
            failed = True
        if not poleL.at_negative_limit:
            print('pole_left failed to reach negative limit')
            failed = True
        if not poleR.at_negative_limit:
            print('pole_right failed to reach negative limit')
            failed = True
        if failed:
            return
        pole.positive_limit = -pole.position
        poleL.positive_limit = -poleL.position
        poleR.positive_limit = -poleR.position
        # move poles toward their positive limits and coast to a stop when the index is detected
        pole.position = poleL.position = poleR.position = 0
        print(f'Seeking encoder index marks')
        pole.seek_index(POLE_LENGTH_USTEPS, 0, PMDAction.SMOOTH_STOP)
        poleL.seek_index(POLE_LENGTH_USTEPS, 0, PMDAction.SMOOTH_STOP)
        poleR.seek_index(POLE_LENGTH_USTEPS, 0, PMDAction.SMOOTH_STOP)
        self._wait_for_motion_complete()
        failed = False
        if not (pmd.GetEventStatus(pole.axis) & PMDEventStatus.BREAKPOINT1):
            print('pole failed to detect encoder index moving to positive limit')
            failed = True
        if not (pmd.GetEventStatus(poleL.axis) & PMDEventStatus.BREAKPOINT1):
            print('pole_left failed to detect encoder index moving to positive limit')
            failed = True
        if not (pmd.GetEventStatus(poleR.axis) & PMDEventStatus.BREAKPOINT1):
            print('pole_right failed to detect encoder index moving to positive limit')
            failed = True
        if failed:
            return
        # move poles toward their negative limits at 1/4 speed and coast to a stop when the index is detected
        pole.seek_index(-POLE_LENGTH_USTEPS, 2, PMDAction.SMOOTH_STOP)
        poleL.seek_index(-POLE_LENGTH_USTEPS, 2, PMDAction.SMOOTH_STOP)
        poleR.seek_index(-POLE_LENGTH_USTEPS, 2, PMDAction.SMOOTH_STOP)
        self._wait_for_motion_complete()
        failed = False
        if not (pmd.GetEventStatus(pole.axis) & PMDEventStatus.BREAKPOINT1):
            print('pole failed to detect encoder index moving to negative limit')
            failed = True
        if not (pmd.GetEventStatus(poleL.axis) & PMDEventStatus.BREAKPOINT1):
            print('pole_left failed to detect encoder index moving to negative limit')
            failed = True
        if not (pmd.GetEventStatus(poleR.axis) & PMDEventStatus.BREAKPOINT1):
            print('pole_right failed to detect encoder index moving to negative limit')
            failed = True
        if failed:
            return
        # move poles toward their positive limits at 1/16 speed and immediately stop when the index is detected
        pole.seek_index(POLE_LENGTH_USTEPS, 4, PMDAction.ABRUPT_STOP)
        poleL.seek_index(POLE_LENGTH_USTEPS, 4, PMDAction.ABRUPT_STOP)
        poleR.seek_index(POLE_LENGTH_USTEPS, 4, PMDAction.ABRUPT_STOP)
        self._wait_for_motion_complete()
        failed = False
        if not (pmd.GetEventStatus(pole.axis) & PMDEventStatus.BREAKPOINT1):
            print('pole failed to detect encoder index moving back to positive limit')
            failed = True
        if not (pmd.GetEventStatus(poleL.axis) & PMDEventStatus.BREAKPOINT1):
            print('pole_left failed to detect encoder index moving back to positive limit')
            failed = True
        if not (pmd.GetEventStatus(poleR.axis) & PMDEventStatus.BREAKPOINT1):
            print('pole_right failed to detect encoder index moving back to positive limit')
            failed = True
        if failed:
            return
        # zero position
        pole.negative_limit = -pole.position
        pole.positive_limit -= pole.position
        poleL.negative_limit = -poleL.position
        poleL.positive_limit -= poleL.position
        poleR.negative_limit = -poleR.position
        poleR.positive_limit -= poleR.position
        pole.position = poleL.position = poleR.position = 0
        # move poles to mechanical zero offsets, if any
        offsets = False
        if pole.mechanical_zero_offset:
            offsets = True
            print(f'moving pole to mechanical zero offset {pole.mechanical_zero_offset} ({pole.mechanical_zero_offset / POLE_USTEPS_PER_MM})')
            pole.apply_mechanical_zero_offset()
        if poleL.mechanical_zero_offset:
            offsets = True
            print(f'moving pole_left to mechanical zero offset {poleL.mechanical_zero_offset} ({poleL.mechanical_zero_offset / POLE_USTEPS_PER_MM})')
            poleL.apply_mechanical_zero_offset()
        if poleR.mechanical_zero_offset:
            offsets = True
            print(f'moving pole_right to mechanical zero offset {poleR.mechanical_zero_offset} ({poleR.mechanical_zero_offset / POLE_USTEPS_PER_MM})')
            poleR.apply_mechanical_zero_offset()
        if offsets:
            self._wait_for_motion_complete()
            pole.negative_limit -= pole.position
            pole.positive_limit -= pole.position
            poleL.negative_limit -= poleL.position
            poleL.positive_limit -= poleL.position
            poleR.negative_limit -= poleR.position
            poleR.positive_limit -= poleR.position
            pole.position = poleL.position = poleR.position = 0
        with open(M2_HOMED_STATE_FILE, 'w') as homed_file:
            homed_file.write('homed')
        
    def change_focus(self, position: float) -> None:
        """Causes M2 stage to move to the specified focus position

        :param position: focus position to move to in millimeters
        """
        pole, poleL, poleR = self._pole, self._poleL, self._poleR
        steps, stepsL, stepsR = pole.position, poleL.position, poleR.position
        focus = (steps + stepsL + stepsR) / (3 * POLE_USTEPS_PER_MM)
        delta = round((position - focus) * POLE_USTEPS_PER_MM)
        if delta == 0:
            return
        at_negative_limit = pole.at_negative_limit or poleL.at_negative_limit or poleR.at_negative_limit
        at_positive_limit = pole.at_positive_limit or poleL.at_positive_limit or poleR.at_positive_limit
        if at_negative_limit and delta < 0:
            print('attempt to move into negative limit')
            return
        if at_positive_limit and delta > 0:
            print('attempt to move into positive limit')
            return
        breakpoint_bitmask = PMDEventStatus.NEGATIVE_LIMIT | PMDEventStatus.POSITIVE_LIMIT | PMDEventStatus.BREAKPOINT1
        breakpoint_value = (breakpoint_bitmask.value << 16) | breakpoint_bitmask.value
        pmd = self._pmd
        pmd.SetBreakpointValue(pole.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
        pmd.SetBreakpointValue(poleL.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
        pmd.SetBreakpointValue(poleR.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
        pmd.SetBreakpoint(pole.axis, PMDBreakpoint.BREAKPOINT1, poleR.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        pmd.SetBreakpoint(poleL.axis, PMDBreakpoint.BREAKPOINT1, pole.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        pmd.SetBreakpoint(poleR.axis, PMDBreakpoint.BREAKPOINT1, poleL.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        pole.change_position(steps + delta)
        poleL.change_position(stepsL + delta)
        poleR.change_position(stepsR + delta)
        self._wait_for_motion_complete()

    def change_pitch(self, arcsecs: float) -> None:
        """Causes M2 stage to move to the specified pitch position

        :param arcsecs: pitch position to move to in arcseconds
        """
        pole, poleL, poleR = self._pole, self._poleL, self._poleR
        steps, stepsL, stepsR = pole.position, poleL.position, poleR.position
        pitch = PITCH_ARCSECS_PER_USTEP * (steps - 0.5 * stepsL - 0.5 * stepsR)
        pitch_delta = arcsecs - pitch
        delta = round(POLE_USTEPS_PER_PITCH_ARCSEC * pitch_delta)
        deltaL = deltaR = round(-POLELR_USTEPS_PER_PITCH_ARCSEC * pitch_delta)
        if pole.at_negative_limit and delta < 0:
            print('attempt to move into negative limit')
            return
        if pole.at_positive_limit and delta > 0:
            print('attempt to move into positive limit')
            return
        if poleL.at_negative_limit and deltaL < 0:
            print('attempt to move into negative limit')
            return
        if poleL.at_positive_limit and deltaL > 0:
            print('attempt to move into positive limit')
            return
        if poleR.at_negative_limit and deltaR < 0:
            print('attempt to move into negative limit')
            return
        if poleR.at_positive_limit and deltaR > 0:
            print('attempt to move into positive limit')
            return
        breakpoint_bitmask = PMDEventStatus.NEGATIVE_LIMIT | PMDEventStatus.POSITIVE_LIMIT | PMDEventStatus.BREAKPOINT1
        breakpoint_value = (breakpoint_bitmask.value << 16) | breakpoint_bitmask.value
        pmd = self._pmd
        pmd.SetBreakpointValue(pole.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
        pmd.SetBreakpointValue(poleL.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
        pmd.SetBreakpointValue(poleR.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
        pmd.SetBreakpoint(pole.axis, PMDBreakpoint.BREAKPOINT1, poleR.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        pmd.SetBreakpoint(poleL.axis, PMDBreakpoint.BREAKPOINT1, pole.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        pmd.SetBreakpoint(poleR.axis, PMDBreakpoint.BREAKPOINT1, poleL.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        pole.change_position(steps + delta)
        poleL.change_position(stepsL + deltaL)
        poleR.change_position(stepsR + deltaR)
        self._wait_for_motion_complete()

    def change_roll(self, arcsecs: float)-> None:
        """Causes M2 stage to move to the specified roll position

        :param arcsecs: roll position to move to in arcseconds
        """
        pole, poleL, poleR = self._pole, self._poleL, self._poleR
        stepsL, stepsR = poleL.position, poleR.position
        roll = ROLL_ARCSECS_PER_USTEP * (stepsR - stepsL)
        roll_delta = arcsecs - roll
        deltaL = round(-POLELR_USTEPS_PER_ROLL_ARCSEC * roll_delta)
        deltaR = round(POLELR_USTEPS_PER_ROLL_ARCSEC * roll_delta)
        if poleL.at_negative_limit and deltaL < 0:
            print('attempt to move into negative limit')
            return
        if poleL.at_positive_limit and deltaL > 0:
            print('attempt to move into positive limit')
            return
        if poleR.at_negative_limit and deltaR < 0:
            print('attempt to move into negative limit')
            return
        if poleR.at_positive_limit and deltaR > 0:
            print('attempt to move into positive limit')
            return
        breakpoint_bitmask = PMDEventStatus.NEGATIVE_LIMIT | PMDEventStatus.POSITIVE_LIMIT | PMDEventStatus.BREAKPOINT1
        breakpoint_value = (breakpoint_bitmask.value << 16) | breakpoint_bitmask.value
        pmd = self._pmd
        pmd.SetBreakpointValue(pole.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
        pmd.SetBreakpointValue(poleL.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
        pmd.SetBreakpointValue(poleR.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
        pmd.SetBreakpoint(pole.axis, PMDBreakpoint.BREAKPOINT1, poleR.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        pmd.SetBreakpoint(poleL.axis, PMDBreakpoint.BREAKPOINT1, pole.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        pmd.SetBreakpoint(poleR.axis, PMDBreakpoint.BREAKPOINT1, poleL.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
        poleL.change_position(stepsL + deltaL)
        poleR.change_position(stepsR + deltaR)
        self._wait_for_motion_complete()
