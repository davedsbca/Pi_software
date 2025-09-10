from __future__ import annotations
import atexit
import json
import logging
from pathlib import Path
import sys
import threading
import time
import typing

from fpga import FPGAInterface
from PY_Motion.main import PMDAxisInterface, PMDCommunicationError
from PY_Motion.commands import PMDCommandError
from PY_Motion.pmd_types import *
from motor import MOTOR_ENABLE_TIME_SECS
from pole import Pole, POLE_LENGTH_MM, POLE_USTEPS_PER_MM, POLE_MOTOR_STOP_TIME_SECS, POLE_MOTOR_SETTLE_TIME_SECS, POLE_USTEPS_TO_MOVE_OFF_LIMIT

# constants, universal
USECS_PER_SEC = 1000000
ARCSECS_PER_RADIAN = 206264.806247

# constants, determined by hardware
M2_PITCH_LENGTH_MM = 87.0
M2_ROLL_LENGTH_MM = 100.46
M2_FOCUS_OFFSET_MM = 58.0  # offset of center of focus from Pole (Pole N)
DAC_GAIN_1X = 0b00000000
DAC_GAIN_2X = 0b10000000

# constants, user configurable
M2_CONFIG_FILE = '/lco/etc/m2.conf'
M2_FAN_LEVEL_FILE = '/lco/state/fan_level'
M2_HOMED_STATE_DIRECTORY = '/tmp/lco/state'
M2_HOMED_STATE_FILE = M2_HOMED_STATE_DIRECTORY + '/homed'
M2_TILT_TOLERANCE = 19.0

# constants, calculated
POLE_LENGTH_USTEPS = round(POLE_LENGTH_MM * POLE_USTEPS_PER_MM)
PITCH_ARCSECS_PER_USTEP = ARCSECS_PER_RADIAN / (M2_PITCH_LENGTH_MM * POLE_USTEPS_PER_MM)
ROLL_ARCSECS_PER_USTEP = ARCSECS_PER_RADIAN / (M2_ROLL_LENGTH_MM * POLE_USTEPS_PER_MM)
POLE_USTEPS_PER_PITCH_ARCSEC = M2_FOCUS_OFFSET_MM / (M2_PITCH_LENGTH_MM * PITCH_ARCSECS_PER_USTEP)
POLELR_USTEPS_PER_PITCH_ARCSEC = (M2_PITCH_LENGTH_MM - M2_FOCUS_OFFSET_MM) / (M2_PITCH_LENGTH_MM * PITCH_ARCSECS_PER_USTEP)
POLELR_USTEPS_PER_ROLL_ARCSEC = 0.5 / ROLL_ARCSECS_PER_USTEP

# M2 FPGA SPI commands
SPI_CMD_READ_ADC = bytearray(b'\x20\x00\x00\x00')
SPI_CMD_GET_FAN_RPM = bytes(b'\x48\x00\x00\x00')
SPI_CMD_SET_FAN_DAC_OUTPUT = bytearray(b'\x44\x00\x00')

log = logging.getLogger()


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


class MotionStopped(Exception):
    """Indicates a commanded M2 stage move was stopped by user request"""
    pass


class M2:
    """Represents the M2 focus/tilt stage

    Note: an M2 object cannot be instantiated directly.  Use the
    :func:`~m2.M2.get_m2` factory method to get the appropriate M2 object
    """
    __instance = None
    __instantiation_key = object()
    _threading_lock = threading.Lock()

    def __init__(self, key: object, pmd: PMDAxisInterface, fpga: FPGAInterface):
        if key != M2.__instantiation_key:
            raise TypeError('M2 instantiation prohibited; use factory method get_m2')
        self._pmd = pmd
        self._fpga = fpga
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
            software_limits = config['software_limits']
            self._negative_limit = float(software_limits['negative_limit'])
            self._positive_limit = float(software_limits['positive_limit'])
            self._maximum_tilt = float(software_limits['maximum_tilt'])
        except FileNotFoundError:
            self._fan_volts = 5
            pole_motor_drive_current_amps = poleL_motor_drive_current_amps = poleR_motor_drive_current_amps = 1.0
            pole_motor_hold_current_amps = poleL_motor_hold_current_amps = poleR_motor_hold_current_amps = 0.1
            pole_mechanical_zero_offset = poleL_mechanical_zero_offset = poleR_mechanical_zero_offset = 0
            self._negative_limit = -POLE_LENGTH_MM / 2
            self._positive_limit = POLE_LENGTH_MM / 2
            self._maximum_tilt = 14240.0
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
                            'negative_limit': self._negative_limit,
                            'positive_limit': self._positive_limit,
                            'maximum_tilt': self._maximum_tilt
                        }
                    }}, indent = 4
                ))
        self._poles = self._pole, self._poleL, self._poleR = (
            Pole(
                pmd, PMDAxis(0),
                pole_motor_drive_current_amps, pole_motor_hold_current_amps, pole_mechanical_zero_offset,
                'pole'
            ),
            Pole(
                pmd, PMDAxis(1),
                poleL_motor_drive_current_amps, poleL_motor_hold_current_amps, poleL_mechanical_zero_offset,
                'pole_left'
            ),
            Pole(
                pmd, PMDAxis(2),
                poleR_motor_drive_current_amps, poleR_motor_hold_current_amps, poleR_mechanical_zero_offset,
                'pole_right'
            )
        )
        self._axes = self._pole.axis, self._poleL.axis, self._poleR.axis
        self._axes_mask = PMDAxisMask.AXIS1 | PMDAxisMask.AXIS2 | PMDAxisMask.AXIS3
        breakpoint_bitmask = PMDEventStatus.NEGATIVE_LIMIT | PMDEventStatus.POSITIVE_LIMIT | PMDEventStatus.BREAKPOINT1
        self._limit_breakpoint_value = (breakpoint_bitmask.value << 16) | breakpoint_bitmask.value
        self._focus = (self._pole.position + self._poleL.position + self._poleR.position) / (3 * POLE_USTEPS_PER_MM)
        self._pitch = PITCH_ARCSECS_PER_USTEP * (self._pole.position - 0.5 * self._poleL.position - 0.5 * self._poleR.position)
        self._roll = ROLL_ARCSECS_PER_USTEP * (self._poleR.position - self._poleL.position)
        if Path(M2_HOMED_STATE_FILE).exists():
            self._restore_pole_limits()
        else:
            Path(M2_HOMED_STATE_DIRECTORY).mkdir(parents=True, exist_ok=True)
        # Restore fan level
        try:
            with open(M2_FAN_LEVEL_FILE, 'r') as state_file:
                self._fan_level = float(state_file.readline())
        except FileNotFoundError:
            self._fan_level = 1.0
        self._set_fan_level()
        # Set up motion thread
        self._motion_thread = threading.Thread(target=self._execute_move_on_event, daemon=True)
        self._motion_thread.name = f'M2 motion (0x{id(self._motion_thread):08X})'
        self._motion_thread_running = False
        self._exit_motion_thread = False
        self._motion_event = threading.Event()
        self._move = None
        self._stop_motion = False
        atexit.register(self._shutdown_M2)
        self._motion_thread.start()

    @classmethod
    def get_m2(cls, pmd: PMDAxisInterface, fpga: FPGAInterface) -> M2:
        """Retrieves the M2 stage instance

        :param pmd: reference to an initialized PMDAxisInterface object
        :param fpga: reference to an initialized FPGAInterface object
        :return: reference to the M2 stage instance
        """
        if 'unittest' in sys.modules.keys():
            return M2(cls.__instantiation_key, pmd, fpga)
        if not cls.__instance:
            with cls._threading_lock:
                if not cls.__instance:
                    cls.__instance = M2(cls.__instantiation_key, pmd, fpga)
        return cls.__instance
    
    def _shutdown_M2(self) -> None:
        """ Releases all system resources used by the M2 stage and cuts power to motors
        """
        self._exit_motion_thread = True
        self._stop_motion = True
        self._motion_event.set()
        self._motion_thread.join(1)
        log.debug(f'Thread {self._motion_thread.name} complete')
        for pole in self._poles:
            pole.shutdown()

    def _restore_pole_limits(self) -> None:
        pole, poleL, poleR = self._poles
        with open(M2_HOMED_STATE_FILE, 'rb') as homed_file:
            poles = json.load(homed_file)['m2']
        pole.negative_limit = float(poles['pole']['negative_limit'])
        pole.positive_limit = float(poles['pole']['positive_limit'])
        poleL.negative_limit = float(poles['pole_left']['negative_limit'])
        poleL.positive_limit = float(poles['pole_left']['positive_limit'])
        poleR.negative_limit = float(poles['pole_right']['negative_limit'])
        poleR.positive_limit = float(poles['pole_right']['positive_limit'])

    def _save_pole_limits(self) -> None:
        pole, poleL, poleR = self._poles
        with open(M2_HOMED_STATE_FILE, 'w') as homed_file:
            homed_file.write(json.dumps(
                {'m2': {
                    'pole': {
                        'negative_limit': pole.negative_limit,
                        'positive_limit': pole.positive_limit
                    },
                    'pole_left': {
                        'negative_limit': poleL.negative_limit,
                        'positive_limit': poleL.positive_limit

                    },
                    'pole_right': {
                        'negative_limit': poleR.negative_limit,
                        'positive_limit': poleR.positive_limit
                    },
                }}, indent = 4
            ))

    def _wait_for_motion_complete(self) -> None:
        """Commands motors to begin moving, polls motion controller until commanded move
            is complete, applies hold current and waits for motors to settle
        """
        pmd = self._pmd
        pmd_lock = pmd.lock
        time.sleep(MOTOR_ENABLE_TIME_SECS) # minimum time required to allow motors to fully energize
        with pmd_lock:
            pmd.MultiUpdate(self._axes_mask)
        for axis in self._axes:
            with pmd_lock:
                status = pmd.GetActivityStatus(axis)
            while status.in_motion:
                time.sleep(0.1)
                with pmd_lock:
                    status = pmd.GetActivityStatus(axis)
        time.sleep(POLE_MOTOR_STOP_TIME_SECS)
        with pmd_lock:
            for pole in self._poles:
                pole.hold_position()
        time.sleep(POLE_MOTOR_SETTLE_TIME_SECS)
        if self._stop_motion:
            raise MotionStopped('stop command received -- motion terminated')

    def _home(self) -> None:
        """Moves M2 stage to its home position
        """
        log.info('Homing M2 stage')
        Path(M2_HOMED_STATE_FILE).unlink(missing_ok=True)
        pole, poleL, poleR = self._poles
        pmd = self._pmd
        pmd_lock = pmd.lock
        # move poles to positive limits
        with pmd_lock:
            pmd.SetBreakpoint(pole.axis, PMDBreakpoint.BREAKPOINT1, pole.axis, PMDAction.NONE, PMDTrigger.NONE)
            pmd.SetBreakpoint(poleL.axis, PMDBreakpoint.BREAKPOINT1, poleL.axis, PMDAction.NONE, PMDTrigger.NONE)
            pmd.SetBreakpoint(poleR.axis, PMDBreakpoint.BREAKPOINT1, poleR.axis, PMDAction.NONE, PMDTrigger.NONE)
            pole.position = poleL.position = poleR.position = 0
            if not pole.at_positive_limit:
                log.info('moving pole to positive limit')
                pole.change_position(POLE_LENGTH_USTEPS)
            if not poleL.at_positive_limit:
                log.info('moving pole_left to positive limit')
                poleL.change_position(POLE_LENGTH_USTEPS)
            if not poleR.at_positive_limit:
                log.info('moving pole_right to positive limit')
                poleR.change_position(POLE_LENGTH_USTEPS)
        self._wait_for_motion_complete()
        failed = False
        with pmd_lock:
            if not pole.at_positive_limit:
                log.warning('MotionError: pole failed to reach positive limit')
                failed = True
            if not poleL.at_positive_limit:
                log.warning('MotionError: pole_left failed to reach positive limit')
                failed = True
            if not poleR.at_positive_limit:
                log.warning('MotionError: pole_right failed to reach positive limit')
                failed = True
        if failed:
            return
        pole.positive_limit = poleL.positive_limit = poleR.positive_limit = 0
        # move poles to negative limits
        with pmd_lock:
            pole.position = poleL.position = poleR.position = 0
            if not pole.at_negative_limit:
                log.info('moving pole to negative limit')
                pole.change_position(-POLE_LENGTH_USTEPS)
            if not poleL.at_negative_limit:
                log.info('moving pole_left to negative limit')
                poleL.change_position(-POLE_LENGTH_USTEPS)
            if not poleR.at_negative_limit:
                log.info('moving pole_right to negative limit')
                poleR.change_position(-POLE_LENGTH_USTEPS)
        self._wait_for_motion_complete()
        failed = False
        with pmd_lock:
            if not pole.at_negative_limit:
                log.warning('MotionError: pole failed to reach negative limit')
                failed = True
            if not poleL.at_negative_limit:
                log.warning('MotionError: pole_left failed to reach negative limit')
                failed = True
            if not poleR.at_negative_limit:
                log.warning('MotionError: pole_right failed to reach negative limit')
                failed = True
        if failed:
            return
        # move poles toward their positive limits and coast to a stop when the index is detected
        with pmd_lock:
            pole.positive_limit, poleL.positive_limit, poleR.positive_limit = -pole.position, -poleL.position, -poleR.position
            pole.position = poleL.position = poleR.position = 0
            log.info(f'Seeking encoder index marks')
            pole.seek_index(POLE_LENGTH_USTEPS, 0, PMDAction.SMOOTH_STOP)
            poleL.seek_index(POLE_LENGTH_USTEPS, 0, PMDAction.SMOOTH_STOP)
            poleR.seek_index(POLE_LENGTH_USTEPS, 0, PMDAction.SMOOTH_STOP)
        self._wait_for_motion_complete()
        failed = False
        with pmd_lock:
            if not (pmd.GetEventStatus(pole.axis) & PMDEventStatus.BREAKPOINT1):
                log.warning('MotionError: pole failed to detect encoder index moving to positive limit')
                failed = True
            if not (pmd.GetEventStatus(poleL.axis) & PMDEventStatus.BREAKPOINT1):
                log.warning('MotionError: pole_left failed to detect encoder index moving to positive limit')
                failed = True
            if not (pmd.GetEventStatus(poleR.axis) & PMDEventStatus.BREAKPOINT1):
                log.warning('MotionError: pole_right failed to detect encoder index moving to positive limit')
                failed = True
        if failed:
            return
        # move poles toward their negative limits at 1/4 speed and coast to a stop when the index is detected
        with pmd_lock:
            pole.seek_index(-POLE_LENGTH_USTEPS, 2, PMDAction.SMOOTH_STOP)
            poleL.seek_index(-POLE_LENGTH_USTEPS, 2, PMDAction.SMOOTH_STOP)
            poleR.seek_index(-POLE_LENGTH_USTEPS, 2, PMDAction.SMOOTH_STOP)
        self._wait_for_motion_complete()
        failed = False
        with pmd_lock:
            if not (pmd.GetEventStatus(pole.axis) & PMDEventStatus.BREAKPOINT1):
                log.warning('MotionError: pole failed to detect encoder index moving to negative limit')
                failed = True
            if not (pmd.GetEventStatus(poleL.axis) & PMDEventStatus.BREAKPOINT1):
                log.warning('MotionError: pole_left failed to detect encoder index moving to negative limit')
                failed = True
            if not (pmd.GetEventStatus(poleR.axis) & PMDEventStatus.BREAKPOINT1):
                log.warning('MotionError: pole_right failed to detect encoder index moving to negative limit')
                failed = True
        if failed:
            return
        # move poles toward their positive limits at 1/16 speed and immediately stop when the index is detected
        with pmd_lock:
            pole.seek_index(POLE_LENGTH_USTEPS, 4, PMDAction.ABRUPT_STOP)
            poleL.seek_index(POLE_LENGTH_USTEPS, 4, PMDAction.ABRUPT_STOP)
            poleR.seek_index(POLE_LENGTH_USTEPS, 4, PMDAction.ABRUPT_STOP)
        self._wait_for_motion_complete()
        failed = False
        with pmd_lock:
            if not (pmd.GetEventStatus(pole.axis) & PMDEventStatus.BREAKPOINT1):
                log.warning('MotionError: pole failed to detect encoder index moving back to positive limit')
                failed = True
            if not (pmd.GetEventStatus(poleL.axis) & PMDEventStatus.BREAKPOINT1):
                log.warning('MotionError: pole_left failed to detect encoder index moving back to positive limit')
                failed = True
            if not (pmd.GetEventStatus(poleR.axis) & PMDEventStatus.BREAKPOINT1):
                log.warning('MotionError: pole_right failed to detect encoder index moving back to positive limit')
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
        with pmd_lock:
            if pole.mechanical_zero_offset:
                log.info(f'moving pole to mechanical zero offset {pole.mechanical_zero_offset} ({pole.mechanical_zero_offset / POLE_USTEPS_PER_MM})')
                pole.apply_mechanical_zero_offset()
                offsets = True
            if poleL.mechanical_zero_offset:
                log.info(f'moving pole_left to mechanical zero offset {poleL.mechanical_zero_offset} ({poleL.mechanical_zero_offset / POLE_USTEPS_PER_MM})')
                poleL.apply_mechanical_zero_offset()
                offsets = True
            if poleR.mechanical_zero_offset:
                log.info(f'moving pole_right to mechanical zero offset {poleR.mechanical_zero_offset} ({poleR.mechanical_zero_offset / POLE_USTEPS_PER_MM})')
                poleR.apply_mechanical_zero_offset()
                offsets = True
        if offsets:
            self._wait_for_motion_complete()
            with pmd_lock:
                pole.negative_limit -= pole.position
                pole.positive_limit -= pole.position
                poleL.negative_limit -= poleL.position
                poleL.positive_limit -= poleL.position
                poleR.negative_limit -= poleR.position
                poleR.positive_limit -= poleR.position
                pole.position = poleL.position = poleR.position = 0
        self._focus = self._pitch = self._roll = 0.0
        self._save_pole_limits()
        log.info('M2 stage homing complete')
        
    def _change_position(self, focus: float, pitch: float, roll: float) -> None:
        """Moves M2 stage to the specified position

        :param focus: target focus position in millimeters
        :param pitch: target pitch in arcseconds
        :param roll: target roll in arcseconds
        """
        steps = round(POLE_USTEPS_PER_MM * focus + POLE_USTEPS_PER_PITCH_ARCSEC * pitch)
        stepsL = round(POLE_USTEPS_PER_MM * focus - POLELR_USTEPS_PER_PITCH_ARCSEC * pitch - POLELR_USTEPS_PER_ROLL_ARCSEC * roll)
        stepsR = round(POLE_USTEPS_PER_MM * focus - POLELR_USTEPS_PER_PITCH_ARCSEC * pitch + POLELR_USTEPS_PER_ROLL_ARCSEC * roll)
        log.info(
            f'Changing M2 stage position to focus={focus:.5f}, pitch={pitch:.5f}, roll={roll:.5f} ({steps}, {stepsL}, {stepsR})'
        )
        pole, poleL, poleR = self._poles
        pmd = self._pmd
        pmd_lock = pmd.lock
        with pmd_lock:
            at_steps, at_stepsL, at_stepsR = pole.position, poleL.position, poleR.position
            at_negative_limit = pole.at_negative_limit or poleL.at_negative_limit or poleR.at_negative_limit
            at_positive_limit = pole.at_positive_limit or poleL.at_positive_limit or poleR.at_positive_limit
        if at_negative_limit and at_positive_limit:
            log.info('moving off BOTH limits')
            with pmd_lock:
                pole.change_position(0)
                poleL.change_position(0)
                poleR.change_position(0)
            self._wait_for_motion_complete()
        elif at_negative_limit:
            log.info('moving off negative limit')
            with pmd_lock:
                pole.change_position(at_steps + POLE_USTEPS_TO_MOVE_OFF_LIMIT)
                poleL.change_position(at_stepsL + POLE_USTEPS_TO_MOVE_OFF_LIMIT)
                poleR.change_position(at_stepsR + POLE_USTEPS_TO_MOVE_OFF_LIMIT)
            self._wait_for_motion_complete()
        elif at_positive_limit:
            log.info('moving off positive limit')
            with pmd_lock:
                pole.change_position(at_steps - POLE_USTEPS_TO_MOVE_OFF_LIMIT)
                poleL.change_position(at_stepsL - POLE_USTEPS_TO_MOVE_OFF_LIMIT)
                poleR.change_position(at_stepsR - POLE_USTEPS_TO_MOVE_OFF_LIMIT)
            self._wait_for_motion_complete()
        breakpoint_value = self._limit_breakpoint_value
        with pmd_lock:
            pmd.SetBreakpointValue(pole.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
            pmd.SetBreakpointValue(poleL.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
            pmd.SetBreakpointValue(poleR.axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
            pmd.SetBreakpoint(pole.axis, PMDBreakpoint.BREAKPOINT1, poleR.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
            pmd.SetBreakpoint(poleL.axis, PMDBreakpoint.BREAKPOINT1, pole.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
            pmd.SetBreakpoint(poleR.axis, PMDBreakpoint.BREAKPOINT1, poleL.axis, PMDAction.ABRUPT_STOP, PMDTrigger.EVENT_STATUS)
            pole.change_position(steps)
            poleL.change_position(stepsL)
            poleR.change_position(stepsR)
        self._wait_for_motion_complete()
        with pmd_lock:
            at_steps, at_stepsL, at_stepsR = pole.position, poleL.position, poleR.position
        at_focus = (at_steps + at_stepsL + at_stepsR) / (3 * POLE_USTEPS_PER_MM)
        at_pitch = PITCH_ARCSECS_PER_USTEP * (at_steps - 0.5 * at_stepsL - 0.5 * at_stepsR)
        at_roll = ROLL_ARCSECS_PER_USTEP * (at_stepsR - at_stepsL)
        in_tolerance = True
        if abs(at_focus - focus) > self._focus_tolerance:
            self._focus = at_focus
            in_tolerance = False
        if abs(at_pitch - pitch) > M2_TILT_TOLERANCE:
            self._pitch = at_pitch
            in_tolerance = False
        if abs(at_roll - roll) > M2_TILT_TOLERANCE:
            self._roll = at_roll
            in_tolerance = False
        if in_tolerance:
            log.info(
                f'M2 stage position is now focus={at_focus:.5f}, pitch={at_pitch:.5f}, roll={at_roll:.5f}'
                f' ({at_steps}, {at_stepsL}, {at_stepsR})'
            )
        else:
            log.warning(
                f'MotionError: M2 stage stopped at focus={at_focus:.5f}, pitch={at_pitch:.5f}, roll={at_roll:.5f}'
                f' ({at_steps}, {at_stepsL}, {at_stepsR})'
            )

    def _change_pole_position(self, pole: Pole, position: float, steps: int) -> None:
        log.info(f'Changing {pole.name} position to {position:.5f} ({steps})')
        pmd = self._pmd
        pmd_lock = pmd.lock
        with pmd_lock:
            pmd.SetBreakpoint(pole.axis, PMDBreakpoint.BREAKPOINT1, pole.axis, PMDAction.NONE, PMDTrigger.NONE)
            pole.change_position(steps)
        self._wait_for_motion_complete()
        with pmd_lock:
            steps_reached = pole.position
            at_steps, at_stepsL, at_stepsR = self._pole.position, self._poleL.position, self._poleR.position
        position_reached = steps_reached * POLE_USTEPS_PER_MM
        at_focus = (at_steps + at_stepsL + at_stepsR) / (3 * POLE_USTEPS_PER_MM)
        at_pitch = PITCH_ARCSECS_PER_USTEP * (at_steps - 0.5 * at_stepsL - 0.5 * at_stepsR)
        at_roll = ROLL_ARCSECS_PER_USTEP * (at_stepsR - at_stepsL)
        self._focus = at_focus
        self._pitch = at_pitch
        self._roll = at_roll
        if abs(position_reached - position) <= self._focus_tolerance:
            log.info(f'{pole.name} position is now {position_reached} ({steps_reached})')
        else:
            log.warning(f'MotionError: {pole.name} stopped at position {position_reached} ({steps_reached})')

    def _execute_move_on_event(self) -> None:
        """Method invoked by the run method of the motion thread of pole axis
        """
        log.debug(f'Thread {self._motion_thread.name} starting')
        while not self._exit_motion_thread:
            self._motion_event.wait()
            self._motion_event.clear()
            if self._exit_motion_thread:
                break
            log.debug(f'Thread {self._motion_thread.name} running')
            try:
                if isinstance(self._move, tuple):
                    self._move[0](*self._move[1:])
                else:
                    self._move()
            except PMDCommunicationError as ex:
                log.error(f'{ex.__class__.__name__}: {ex}')
            except PMDCommandError as ex:
                log.error(f'{ex.__class__.__name__}: {ex.command} - {ex.message}')
            except MotionStopped as ex:
                log.info(f'{ex.__class__.__name__}: {ex}')
            with self.__class__._threading_lock:
                self._motion_thread_running = False
                self._stop_motion = False

    def _exceeds_software_limits(self, steps: int, stepsL: int, stepsR: int):
        """Returns an error message if the specified pole positions would exceeed the
           configured software limits

           :param steps: proposed 'pole' (aka self._pole) position in steps
           :param stepsL: proposed 'pole_left' (aka self._poleL) position in steps
           :param stepsR: proposed 'pole_right' (aka self._poleR) position in steps
           :return: appropriate error message string if limit is exceeded, otherwise None
        """
        focus = (steps + stepsL + stepsR) / (3 * POLE_USTEPS_PER_MM)
        if focus < self._negative_limit:
            return 'attempt to move exceeds negative software limit'
        if focus > self._positive_limit:
            return 'attempt to move exceeds positive software limit'
        pitch = PITCH_ARCSECS_PER_USTEP * (steps - 0.5 * stepsL - 0.5 * stepsR)
        roll = ROLL_ARCSECS_PER_USTEP * (stepsR - stepsL)
        if abs(pitch) > self._maximum_tilt or abs(roll) > self._maximum_tilt:
            return 'attempt to move exceeds software maximum tilt limit'
        return None

    def _change_position_of_pole(self, pole: Pole, position: float, steps: int)-> typing.Tuple[bool, str]:
        """Causes the specified M2 stage pole to start moving to the specified position

        :param pole: pole to move
        :param position: position to move to in millimeters
        :param steps: step position to move to
        :return: False if M2 stage pole is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        pmd = self._pmd
        with pmd.lock:
            if pole.at_negative_limit and steps < pole.position:
                return False, 'attempt to move into negative limit'
            if pole.at_positive_limit and steps > pole.position:
                return False, 'attempt to move into positive limit'
        if self._motion_thread_running:
            return False, 'M2 stage is currently in motion'
        with self.__class__._threading_lock:
            if self._motion_thread_running:
                return False, 'M2 stage is currently in motion'
            self._motion_thread_running = True
            self._move = (self._change_pole_position, pole, position, steps)
        self._motion_event.set()
        return True, ''

    def _set_fan_level(self) -> None:
        """Adjusts output voltage of DAC controlling fan speed based on current value
           of _fan_level parameter
        """
        gain = DAC_GAIN_2X if self._fan_volts == 10 else DAC_GAIN_1X
        output = round(4096.0 * self._fan_level)
        if output > 4095:
            output = 4095
        SPI_CMD_SET_FAN_DAC_OUTPUT[1] = gain | output >> 8
        SPI_CMD_SET_FAN_DAC_OUTPUT[2] = output & 0xff
        fpga = self._fpga
        with fpga.lock:
            fpga.xfer(SPI_CMD_SET_FAN_DAC_OUTPUT)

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
        with self._pmd.lock:
            steps, stepsL, stepsR = self._pole.position, self._poleL.position, self._poleR.position
        return (steps + stepsL + stepsR) / (3 * POLE_USTEPS_PER_MM)

    def get_pitch(self) -> float:
        """Returns pitch of M2 stage

        :return: pitch in arcseconds
        """
        with self._pmd.lock:
            steps, stepsL, stepsR = self._pole.position, self._poleL.position, self._poleR.position
        return PITCH_ARCSECS_PER_USTEP * (steps - 0.5 * stepsL - 0.5 * stepsR)

    def get_roll(self) -> float:
        """Returns roll of M2 stage

        :return: roll in arcseconds
        """
        with self._pmd.lock:
            stepsL, stepsR = self._poleL.position, self._poleR.position
        return ROLL_ARCSECS_PER_USTEP * (stepsR - stepsL)

    def get_position(self) -> typing.Tuple[float, float, float, bool, bool]:
        """Returns position of M2 stage

        :return: focus position in millimeters and pitch and roll in arcseconds,
                 True if M2 stage is at the negative limit, True if M2 stage is at the
                 positive limit
        """
        pole, poleL, poleR = self._poles
        with self._pmd.lock:
            steps, stepsL, stepsR = pole.position, poleL.position, poleR.position
            at_negative_limit = pole.at_negative_limit or poleL.at_negative_limit or poleR.at_negative_limit
            at_positive_limit = pole.at_positive_limit or poleL.at_positive_limit or poleR.at_positive_limit
        focus = (steps + stepsL + stepsR) / (3 * POLE_USTEPS_PER_MM)
        pitch = PITCH_ARCSECS_PER_USTEP * (steps - 0.5 * stepsL - 0.5 * stepsR)
        roll = ROLL_ARCSECS_PER_USTEP * (stepsR - stepsL)
        return focus, pitch, roll, at_negative_limit, at_positive_limit

    def get_moving(self) -> bool:
        """Returns True if M2 stage is currently moving

        :return: True if M2 stage is currently moving
        """
        return self._motion_thread_running

    def get_homed(self) -> bool:
        """Returns True if M2 stage is currently homing or has been successfully homed

        :return: True if M2 stage is currently homing or has been successfully homed
        """
        return Path(M2_HOMED_STATE_FILE).exists() or (self._motion_thread_running and self._move == self._home)

    def get_pole_limits(self) -> typing.Tuple[float, float, float, float, float, float]:
        """Returns hard limits of M2 stage poles as measured during the homing process

        :return: positions in millimeters of negative and positive hard limits
                 for each of poleN, poleW and poleE respectively
        """
        pole, poleL, poleR = self._poles
        return (
            pole.negative_limit / POLE_USTEPS_PER_MM, pole.positive_limit / POLE_USTEPS_PER_MM,
            poleL.negative_limit / POLE_USTEPS_PER_MM, poleL.positive_limit / POLE_USTEPS_PER_MM,
            poleR.negative_limit / POLE_USTEPS_PER_MM, poleR.positive_limit / POLE_USTEPS_PER_MM
        )

    def get_m2_status(self) -> M2Status:
        """Returns status of M2 stage

        :return: focus position in millimeters and pitch and roll in arcseconds;
                 position and limit stats for each of poleN, poleW and poleE respectively,
                 True if M2 stage if currently moving
        """
        pole, poleL, poleR = self._poles
        with self._pmd.lock:
            steps, stepsL, stepsR = pole.position, poleL.position, poleR.position
            pole = PoleStatus(steps / POLE_USTEPS_PER_MM, pole.at_negative_limit, pole.at_positive_limit)
            pole_left = PoleStatus(stepsL / POLE_USTEPS_PER_MM, poleL.at_negative_limit, poleL.at_positive_limit)
            pole_right = PoleStatus(stepsR / POLE_USTEPS_PER_MM, poleR.at_negative_limit, poleR.at_positive_limit)
        focus = (steps + stepsL + stepsR) / (3 * POLE_USTEPS_PER_MM)
        pitch = PITCH_ARCSECS_PER_USTEP * (steps - 0.5 * stepsL - 0.5 * stepsR)
        roll = ROLL_ARCSECS_PER_USTEP * (stepsR - stepsL)
        return M2Status(focus, pitch, roll, pole, pole_left, pole_right, self._motion_thread_running)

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
        if self._motion_thread_running:
            return False
        with self.__class__._threading_lock:
            if self._motion_thread_running:
                return False
            self._motion_thread_running = True
            self._move = self._home
        self._motion_event.set()
        return True

    def change_focus(self, focus: float) -> typing.Tuple[bool, str]:
        """Causes M2 stage to start moving to the specified focus position

        :param focus: focus position to move to in millimeters
        :return: False if M2 stage is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        if self._motion_thread_running:
            return False, 'M2 stage is currently in motion'
        pole, poleL, poleR = self._poles
        with self._pmd.lock:
            at_negative_limit = pole.at_negative_limit or poleL.at_negative_limit or poleR.at_negative_limit
            at_positive_limit = pole.at_positive_limit or poleL.at_positive_limit or poleR.at_positive_limit
        if at_negative_limit and focus < self._focus:
            return False, 'attempt to move into negative limit'
        if at_positive_limit and focus > self._focus:
            return False, 'attempt to move into positive limit'
        if self._motion_thread_running:
            return False, 'M2 stage is currently in motion'
        with self.__class__._threading_lock:
            if self._motion_thread_running:
                return False, 'M2 stage is currently in motion'
            self._motion_thread_running = True
            self._move = (self._change_position, focus, self._pitch, self._roll)
        self._focus = focus
        self._motion_event.set()
        return True, ''

    def change_pitch(self, pitch: float) -> typing.Tuple[bool, str]:
        """Causes M2 stage to start moving to the specified pitch position

        :param pitch: pitch position to move to in arcseconds
        :return: False if M2 stage is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        if self._motion_thread_running:
            return False, 'M2 stage is currently in motion'
        focus, roll = self._focus, self._roll
        steps = round(POLE_USTEPS_PER_MM * focus + POLE_USTEPS_PER_PITCH_ARCSEC * pitch)
        stepsL = round(POLE_USTEPS_PER_MM * focus - POLELR_USTEPS_PER_PITCH_ARCSEC * pitch - POLELR_USTEPS_PER_ROLL_ARCSEC * roll)
        stepsR = round(POLE_USTEPS_PER_MM * focus - POLELR_USTEPS_PER_PITCH_ARCSEC * pitch + POLELR_USTEPS_PER_ROLL_ARCSEC * roll)
        pole, poleL, poleR = self._poles
        with self._pmd.lock:
            if pole.at_negative_limit and steps < pole.position:
                return False, 'attempt to move into negative limit'
            if pole.at_positive_limit and steps > pole.position:
                return False, 'attempt to move into positive limit'
            if poleL.at_negative_limit and stepsL < poleL.position:
                return False, 'attempt to move into negative limit'
            if poleL.at_positive_limit and stepsL > poleL.position:
                return False, 'attempt to move into positive limit'
            if poleR.at_negative_limit and stepsR < poleR.position:
                return False, 'attempt to move into negative limit'
            if poleR.at_positive_limit and stepsR > poleR.position:
                return False, 'attempt to move into positive limit'
        if self._motion_thread_running:
            return False, 'M2 stage is currently in motion'
        with self.__class__._threading_lock:
            if self._motion_thread_running:
                return False, 'M2 stage is currently in motion'
            self._motion_thread_running = True
            self._move = (self._change_position, focus, pitch, roll)
        self._pitch = pitch
        self._motion_event.set()
        return True, ''

    def change_roll(self, roll: float)-> typing.Tuple[bool, str]:
        """Causes M2 stage to start moving to the specified roll position

        :param roll: roll position to move to in arcseconds
        :return: False if M2 stage is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        if self._motion_thread_running:
            return False, 'M2 stage is currently in motion'
        focus, pitch = self._focus, self._pitch
        stepsL = round(POLE_USTEPS_PER_MM * focus - POLELR_USTEPS_PER_PITCH_ARCSEC * pitch - POLELR_USTEPS_PER_ROLL_ARCSEC * roll)
        stepsR = round(POLE_USTEPS_PER_MM * focus - POLELR_USTEPS_PER_PITCH_ARCSEC * pitch + POLELR_USTEPS_PER_ROLL_ARCSEC * roll)
        _, poleL, poleR = self._poles
        with self._pmd.lock:
            if poleL.at_negative_limit and stepsL < poleL.position:
                return False, 'attempt to move into negative limit'
            if poleL.at_positive_limit and stepsL > poleL.position:
                return False, 'attempt to move into positive limit'
            if poleR.at_negative_limit and stepsR < poleR.position:
                return False, 'attempt to move into negative limit'
            if poleR.at_positive_limit and stepsR > poleR.position:
                return False, 'attempt to move into positive limit'
        if self._motion_thread_running:
            return False, 'M2 stage is currently in motion'
        with self.__class__._threading_lock:
            if self._motion_thread_running:
                return False, 'M2 stage is currently in motion'
            self._motion_thread_running = True
            self._move = (self._change_position, focus, pitch, roll)
        self._roll = roll
        self._motion_event.set()
        return True, ''

    def get_pole_position(self) -> typing.Tuple[float, bool, bool]:
        """Returns position of 'pole' (aka self._pole)

        :return: position in millimeters, True if pole is at the negative limit, True if pole is at the
                 positive limit
        """
        pole = self._pole
        with self._pmd.lock:
            position, at_negative_limit, at_positive_limit = (
                pole.position / POLE_USTEPS_PER_MM, pole.at_negative_limit, pole.at_positive_limit
            )
        return position, at_negative_limit, at_positive_limit

    def change_pole_position(self, position: float)-> typing.Tuple[bool, str]:
        """Causes 'pole' (aka self._pole) to start moving to the specified position

        :param position: position to move to in millimeters
        :return: False if an M2 stage pole is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        if self._motion_thread_running:
            return False, 'M2 stage is currently in motion'
        steps = round(position * POLE_USTEPS_PER_MM)
        errmsg = self._exceeds_software_limits(steps, self._poleL.position, self._poleR.position)
        if errmsg:
            return False, errmsg
        return self._change_position_of_pole(self._pole, position, steps)

    def get_pole_left_position(self) -> typing.Tuple[float, bool, bool]:
        """Returns position of 'pole_left' (aka self._poleL)

        :return: position in millimeters, True if pole is at the negative limit, True if pole is at the
                 positive limit
        """
        poleL = self._poleL
        with self._pmd.lock:
            position, at_negative_limit, at_positive_limit = (
                poleL.position / POLE_USTEPS_PER_MM, poleL.at_negative_limit, poleL.at_positive_limit
            )
        return position, at_negative_limit, at_positive_limit

    def change_pole_left_position(self, position: float)-> typing.Tuple[bool, str]:
        """Causes 'pole_left' (aka self._poleL) to start moving to the specified position

        :param position: position to move to in millimeters
        :return: False if an M2 stage pole is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        if self._motion_thread_running:
            return False, 'M2 stage is currently in motion'
        stepsL = round(position * POLE_USTEPS_PER_MM)
        errmsg = self._exceeds_software_limits(self._pole.position, stepsL, self._poleR.position)
        if errmsg:
            return False, errmsg
        return self._change_position_of_pole(self._poleL, position, stepsL)

    def get_pole_right_position(self) -> typing.Tuple[float, bool, bool]:
        """Returns position of 'pole_right' (aka self._poleR)

        :return: position in millimeters, True if pole is at the negative limit, True if pole is at the
                 positive limit
        """
        poleR = self._poleR
        with self._pmd.lock:
            position, at_negative_limit, at_positive_limit = (
                poleR.position / POLE_USTEPS_PER_MM, poleR.at_negative_limit, poleR.at_positive_limit
            )
        return position, at_negative_limit, at_positive_limit

    def change_pole_right_position(self, position: float)-> typing.Tuple[bool, str]:
        """Causes 'pole_right' (aka self._poleR) to start moving to the specified position

        :param position: position to move to in millimeters
        :return: False if an M2 stage pole is already busy moving or an attempt is made to move
                 into a limit, otherwise True
        """
        if self._motion_thread_running:
            return False, 'M2 stage is currently in motion'
        stepsR = round(position * POLE_USTEPS_PER_MM)
        errmsg = self._exceeds_software_limits(self._pole.position, self._poleL.position, stepsR)
        if errmsg:
            return False, errmsg
        return self._change_position_of_pole(self._poleR, position, stepsR)

    def stop(self) -> None:
        """Causes the M2 stage to immediately stop moving
        """
        if not self._motion_thread_running:
            return
        with self.__class__._threading_lock:
            if not self._motion_thread_running:
                return
            self._stop_motion = True
        pmd = self._pmd
        with pmd.lock:
            for axis in self._axes:
                pmd.SetStopMode(axis, PMDStopMode.ABRUPT_STOP)
            pmd.MultiUpdate(self._axes_mask)
                
    def get_temperatures(self) -> typing.Tuple[float, float, float, float, float, float]:
        """Return current M2 temperature sensor readings

        :return: IR1, IR2, IR3, mainboard, OTA truss node and mid truss temperatures in degrees Celcius
        """
        fpga = self._fpga
        with fpga.lock:
            SPI_CMD_READ_ADC[0] = 0x23
            response = fpga.xfer(SPI_CMD_READ_ADC)
            value = int.from_bytes(response[-2:], 'big')
            ir1_degc = ((5.0 * value) / 0xffff - 2.000481) * 14.871657595
            SPI_CMD_READ_ADC[0] = 0x24
            response = fpga.xfer(SPI_CMD_READ_ADC)
            value = int.from_bytes(response[-2:], 'big')
            ir2_degc = ((5.0 * value) / 0xffff - 2.000481) * 14.871657595
            SPI_CMD_READ_ADC[0] = 0x25
            response = fpga.xfer(SPI_CMD_READ_ADC)
            value = int.from_bytes(response[-2:], 'big')
            ir3_degc = ((5.0 * value) / 0xffff - 2.000481) * 14.871657595
            SPI_CMD_READ_ADC[0] = 0x20
            response = fpga.xfer(SPI_CMD_READ_ADC)
            value = int.from_bytes(response[-2:], 'big')
            board_degc = (500.0 * value) / 0xffff - 273.15
            SPI_CMD_READ_ADC[0] = 0x21
            response = fpga.xfer(SPI_CMD_READ_ADC)
            value = int.from_bytes(response[-2:], 'big')
            ota_truss_node_degc = (500.0 * value) / 0xffff - 273.15
            SPI_CMD_READ_ADC[0] = 0x22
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

