import os
import sys
import time
from typing import Callable, Optional

from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

from state import print_axis_state_header, print_axis_state


pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)


def show_usage() -> int:
    print('''Show PMD axis motor state
Usage: showaxis [<axis> [<event | activ | signal | error> [--help]]] | --help

Columns displayed:
 Time (s) - elapsed time in seconds (only relevant when moving)
     Axis - axis number
    Flags - status of negative limit, positive limit, index and home flags as '-+IH'
   Target - position the axis was last commanded to move to in steps
   Actual - current position according to the encoder (if present)
Pos Error - difference between the current position and the current
            position the axis should be in based on the number of motor steps
            issued by the controller
    Event - Event Status register value in hex
    Activ - Activity Status register value in hex
   Signal - Signal Status register value in hex
    Error - Instruction Error register value in hex

Examples:

  showaxis 0
  Shows state of axis 0

  showaxis 1 event
  Displays the value of the event register on axis 1

  showaxis 2 activ --help
  Displays the meaning of the bits of the activ register on axis 2
    ''')
    return os.EX_OK


def bad_param(msg: str, usage: Callable = None) -> int:
    print(msg, file=sys.stderr)
    if usage:
        usage()
    return os.EX_USAGE


def software_bug() -> int:
    print('general failure - software bug', file=sys.stderr)
    return os.EX_SOFTWARE


def show_state(axis_id: int) -> int:
    print_axis_state_header()
    print_axis_state(pmd, axis_id)
    return os.EX_OK


allRegisters = [
    'event',
    'activ',
    'signal',
    'error'
]


def show_registers() -> int:
    print('Valid registers are:')
    for i in allRegisters:
        print(f'    {i}')
    return os.EX_OK


def get_register(name: str) -> Optional[str]:
    return name if name in allRegisters else None


def print_register_header(name: str, axis_id: int, value: int) -> None:
    tv = time.time()
    print(f'   Time (s)    Axis {name}')
    print(f'{tv:14.3f} {axis_id:4} 0x{value:04x}', end='')
    if value != 0:
        print(' =', end='')


def show_event_register(axis_id: int) -> int:
    event_status = pmd.GetEventStatus(PMDAxis(axis_id))
    print_register_header(' Event', axis_id, event_status.value)
    if event_status & PMDEventStatus.BREAKPOINT2:
        print(' BREAKPOINT_2', end='')
    if event_status & PMDEventStatus.CURRENT_FOLDBACK:
        print(' CURRENT_FOLDBACK', end='')
    if event_status & PMDEventStatus.COMMUTATION_ERROR:
        print(' COMMUTATION_ERROR', end='')
    if event_status & PMDEventStatus.DRIVE_EXCEPTION:
        print(' DRIVE_EXCEPTION', end='')
    if event_status & PMDEventStatus.OVERTEMPERATURE:
        print(' OVERTEMPERATURE_FAULT', end='')
    if event_status & PMDEventStatus.DRIVE_DISABLED:
        print(' DRIVE_DISABLED', end='')
    if event_status & PMDEventStatus.INSTRUCTION_ERROR:
        print(' INSTRUCTION_ERROR', end='')
    if event_status & PMDEventStatus.NEGATIVE_LIMIT:
        print(' NEGATIVE_LIMIT', end='')
    if event_status & PMDEventStatus.POSITIVE_LIMIT:
        print(' POSITIVE_LIMIT', end='')
    if event_status & PMDEventStatus.MOTION_ERROR:
        print(' MOTION_ERROR', end='')
    if event_status & PMDEventStatus.CAPTURE_RECEIVED:
        print(' POSITION_CAPTURED', end='')
    if event_status & PMDEventStatus.BREAKPOINT1:
        print(' BREAKPOINT_1', end='')
    if event_status & PMDEventStatus.WRAP_AROUND:
        print(' ENCODER_WRAPAROUND', end='')
    if event_status & PMDEventStatus.MOTION_COMPLETE:
        print(' MOTION_COMPLETE', end='')
    print('')
    return os.EX_OK


def show_activity_register(axis_id: int) -> int:
    activity_status = pmd.GetActivityStatus(PMDAxis(axis_id))
    print_register_header(' Activ', axis_id, activity_status.value)
    if activity_status.profile_mode == PMDProfileMode.S_CURVE.value:
        print(f' PROFILE_SEGMENT_{activity_status.profile_segment}', end='')
    if activity_status.in_negative_limit:
        print(' NEGATIVE_LIMIT', end='')
    if activity_status.in_positive_limit:
        print(' POSITIVE_LIMIT', end='')
    if activity_status.in_motion:
        print(' IN_MOTION', end='')
    if activity_status.position_capture:
        print(' POSITION_CAPTURE', end='')
    if activity_status.motor_on:
        print(' MOTOR_ON', end='')
    if activity_status.axis_settled:
        print(' AXIS_SETTLED', end='')
    if activity_status.profile_mode == PMDProfileMode.ELECTRONIC_GEAR.value:
        print(' ELECTRONICGEAR_PROFILE', end='')
    if activity_status.profile_mode == PMDProfileMode.S_CURVE.value:
        print(' SCURVE_PROFILE', end='')
    if activity_status.profile_mode == PMDProfileMode.VELOCITY_CONTOURING.value:
        print(' VELOCITYCONTOURING_PROFILE', end='')
    if activity_status.profile_mode == PMDProfileMode.TRAPEZOIDAL:
        print(' TRAPEZOIDAL_PROFILE', end='')
    if activity_status.tracking:
        print(' IN_TRACKING_WINDOW', end='')
    if activity_status.at_max_velocity:
        print(' AT_MAX_VELOCITY', end='')
    print('')
    return os.EX_OK


def show_signal_register(axis_id: int) -> int:
    signal_status = pmd.GetSignalStatus(PMDAxis(axis_id))
    print_register_header('Signal', axis_id, signal_status.value)
    if signal_status & PMDSignalStatus.FAULT_OUT:
        print(' FAULT_OUT', end='')
    if signal_status & PMDSignalStatus.ENABLE_IN:
        print(' ENABLE_IN', end='')
    if not (signal_status & PMDSignalStatus.AXIS_OUT):
        print(' AXIS_OUT', end='')
    if not (signal_status & PMDSignalStatus.HALL_C):
        print(' HALL_C', end='')
    if not (signal_status & PMDSignalStatus.HALL_B):
        print(' HALL_B', end='')
    if not (signal_status & PMDSignalStatus.HALL_A):
        print(' HALL_A', end='')
    if not (signal_status & PMDSignalStatus.AXIS_IN):
        print(' AXIS_IN', end='')
    if not (signal_status & PMDSignalStatus.NEGATIVE_LIMIT):
        print(' NEGATIVE_LIMIT', end='')
    if not (signal_status & PMDSignalStatus.POSITIVE_LIMIT):
        print(' POSITIVE_LIMIT', end='')
    if not (signal_status & PMDSignalStatus.HOME):
        print(' CAPTURE_INPUT', end='')
    if not (signal_status & PMDSignalStatus.ENCODER_INDEX):
        print(' ENCODER_INDEX', end='')
    if not (signal_status & PMDSignalStatus.ENCODER_B):
        print(' ENCODER_B', end='')
    if not (signal_status & PMDSignalStatus.ENCODER_A):
        print(' ENCODER_A', end='')
    print('')
    return os.EX_OK


allInstructionErrors = {
    0x00: 'No error',
    0x01: 'Processor reset',
    0x02: 'Invalid instruction',
    0x03: 'Invalid axis',
    0x04: 'Invalid parameter',
    0x05: 'Trace running',
    0x06: 'Reserved error code',
    0x07: 'Block out of bounds',
    0x08: 'Trace buffer zero (0)',
    0x09: 'Bad serial checksum',
    0x0a: 'Reserved error code',
    0x0b: 'Invalid negative value',
    0x0c: 'Invalid parameter change',
    0x0d: 'Invalid move after event-triggered stop',
    0x0e: 'Invalid move into limit',
    0x10: 'Invalid Operating Mode restore after event-triggered change',
    0x11: 'Invalid Operating Mode for command',
    0x12: 'Invalid register state for command',
    0x13: 'Reserved error code',
    0x14: 'Command invalid without Atlas amplifier',
    0x15: 'Incorrect Atlas command checksum',
    0x16: 'Invalid Atlas command protocol',
    0x17: 'Invalid Atlas command timing',
    0x18: 'Invalid Atlas torque command detected',
    0x19: 'Reserved error code'
}


def show_error_register(axis_id: int) -> int:
    instruction_error = pmd.GetInstructionError()
    print_register_header(' Error', axis_id, instruction_error)
    msg = allInstructionErrors.get(instruction_error, 'Unknown error code')
    print(f' {msg}')
    return os.EX_OK


def show_register_state(axis_id: int, name: str) -> int:
    if name == 'event':
        return show_event_register(axis_id)
    if name == 'activ':
        return show_activity_register(axis_id)
    if name == 'signal':
        return show_signal_register(axis_id)
    if name == 'error':
        return show_error_register(axis_id)
    return software_bug()


def show_event_register_help() -> int:
    print('''Event Status register format

     bit 0 - motion complete
     bit 1 - encoder wrap-around occurred
     bit 2 - breakpoint 1 triggered
     bit 3 - position capture occurred
     bit 4 - motion error occurred
     bit 5 - positive limit entered
     bit 6 - negative limit entered
     bit 7 - instruction error occurred
     bit 8 - disable due to enable line occurred
     bit 9 - overtemperature condition occurred
    bit 10 - drive exception occurred
    bit 11 - commutation error occurred
    bit 12 - current foldback occurred
    bit 13 - reserved, not used, may be 0 or 1
    bit 14 - breakpoint 2 triggered
    bit 15 - reserved, not used, may be 0 or 1
    ''')
    return os.EX_OK


def show_activity_register_help() -> int:
    print('''Activity Status register format

     bit 0 - phasing initialized (brushless DC motor only)
     bit 1 - at maximum velocity
     bit 2 - within tracking window
  bits 3-5 - profile mode: 000 = Trapezoidal
                           001 = Velocity Contouring
                           010 = S-curve
                           011 - Electronic Gear
     bit 6 - reserved, not used, may be 0 or 1
     bit 7 - axis settled
     bit 8 - position loop/trajectory enabled
     bit 9 - position captured
    bit 10 - in motion
    bit 11 - in positive limit
    bit 12 - in negative limit
bits 13-15 - S-curve profile segment (0-7)
    ''')
    return os.EX_OK


def show_signal_register_help() -> int:
    print('''Signal Status register format

     bit 0 - Encoder A
     bit 1 - Encoder B
     bit 2 - Encoder Index
     bit 3 - Capture Input / Home
     bit 4 - Positive Limit
     bit 5 - Negative Limit
     bit 6 - AxisIn
     bit 7 - Hall A
     bit 8 - Hall B
     bit 9 - Hall C
    bit 10 - AxisOut
bits 11-12 - reserved
    bit 13 - /Enable In
    bit 14 - FaultOut
    bit 15 - reserved
    ''')
    return os.EX_OK


def show_error_register_help() -> int:
    print('''Instruction error register values

     0x0 - No error
     0x1 - Processor reset
     0x2 - Invalid instruction
     0x3 - Invalid axis
     0x4 - Invalid parameter
     0x5 - Trace running
     0x6 - reserved
     0x7 - Block out of bounds
     0x8 - Trace buffer zero (0)
     0x9 - Bad serial checksum
     0xa - reserved
     0xb - Invalid negative value
     0xc - Invalid parameter change
     0xd - Invalid move after event-triggered stop
     0xe - Invalid move into limit
     0xf - reserved
    0x10 - Invalid Operating Mode restore after event-triggered change
    0x11 - Invalid Operating Mode for command
    0x12 - Invalid register state for command
    0x13 - reserved
    0x14 - Command Invalid without Atlas amplifier
    0x15 - Incorrect Atlas command checksum
    0x16 - Invalid Atlas command protocol
    0x17 - Invalid Atlas command timing
    0x18 - Invalid Atlas torque command detected
    0x19 - reserved
    0x1a - Atlas command invalid in flash mode
    ''')
    return os.EX_OK


def show_register_help(name: str) -> int:
    if name == 'event':
        return show_event_register_help()
    if name == 'activ':
        return show_activity_register_help()
    if name == 'signal':
        return show_signal_register_help()
    if name == 'error':
        return show_error_register_help()
    return software_bug()


argc = len(sys.argv)

if argc == 1 or (argc == 2 and sys.argv[1] == '--help'):
    sys.exit(show_usage())

if argc > 4:
    sys.exit(bad_param('unrecognized command parameters', show_usage))

try:
    axis_id = int(sys.argv[1])
except ValueError:
    sys.exit(bad_param('bad axis number', show_usage))
if axis_id < 0 or axis_id > 3:
    sys.exit(bad_param('axis number out of range (0-3)', show_usage))

if argc == 2:
    sys.exit(show_state(axis_id))

register_name = get_register(sys.argv[2])
if register_name is None:
    sys.exit(bad_param('unrecognized register name', show_registers))

if argc == 4 and sys.argv[3] == '--help':
    sys.exit(show_register_help(register_name))

sys.exit(show_register_state(axis_id, register_name))
