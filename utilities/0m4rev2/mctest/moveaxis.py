import os
import signal
import sys
import time
from typing import Callable

from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

from currents import get_run_current, get_hold_current
from state import print_axis_state_header, print_axis_state

# constants, determined by hardware
MOTOR_CONTROL_IO_BASE_ADDR = 0x00
MOTOR_CURRENT_IO_BASE_ADDR = 0x02
MOTOR_ENABLED_NOT_RESET = 0x00
MOTOR_DISABLED_AND_RESET = 0x03
MOTOR_ENABLE_TIME_SECONDS = 0.3
MOTOR_DISABLE_TIME_SECONDS = 0.1
MOTOR_CURRENT_MAX = 2.5


class SignalCatcher:

    def __init__(self, signal_to_catch):
        self.signal_to_catch = signal_to_catch
        self.caught = False
        signal.signal(signal_to_catch, self.handle_signal)

    def handle_signal(self, signum, frame):
        signal.signal(self.signal_to_catch, signal.SIG_DFL)
        self.caught = True


pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA0', 115200)


def show_usage() -> int:
    print('''Move motor axis
Usage: moveaxis [<axis> @<position>]
         to move to an absolute position
   or: moveaxis <axis> +<distance>|-<distance>
         to move a relative distance
   or: moveaxis <axis> +index|-index [abrupt|smooth]
         to move in the indicated direction to the next index position,
         stopping in the indicated manner (if any, default is abrupt)
   or: moveaxis <axis> +limit|-limit
         to move to the positive or negative limit

Examples:

  moveaxis 0 @5000
  Moves axis 0 to the absolute position 5000 steps from mechanical zero

  moveaxis 1 -50
  Moves axis 1 50 steps towards the negative limit

  moveaxis 2 +limit
  Moves axis 2 to the positive limit

  See showaxis --help for an explanation of the output values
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


def clear_position_error(axis: PMDAxis) -> None:
    position = pmd.GetActualPosition(axis)
    pmd.SetActualPosition(axis, position)


def enable_axis(axis: PMDAxis) -> None:
    print_axis_state_header()
    print_axis_state(pmd, axis.value)
    run_current = get_run_current(axis.value)
    pmd.WriteIO(MOTOR_CURRENT_IO_BASE_ADDR + 4 * axis.value, int((run_current * 0xFFFF) / MOTOR_CURRENT_MAX))
    pmd.WriteIO(MOTOR_CONTROL_IO_BASE_ADDR + 4 * axis.value, MOTOR_ENABLED_NOT_RESET)
    time.sleep(MOTOR_ENABLE_TIME_SECONDS)
    print_axis_state(pmd, axis.value)
    clear_position_error(axis)


def disable_axis(axis: PMDAxis) -> None:
    print_axis_state(pmd, axis.value)
    hold_current = get_hold_current(axis.value)
    pmd.WriteIO(MOTOR_CURRENT_IO_BASE_ADDR + 4 * axis.value, int((hold_current * 0xFFFF) / MOTOR_CURRENT_MAX))
    if hold_current == 0:
        pmd.WriteIO(MOTOR_CONTROL_IO_BASE_ADDR + 4 * axis.value, MOTOR_DISABLED_AND_RESET)
    time.sleep(MOTOR_DISABLE_TIME_SECONDS)
    print_axis_state(pmd, axis.value)
    clear_position_error(axis)


def execute_move(axis: PMDAxis, velocity: int) -> None:
    ctrl_c = SignalCatcher(signal.SIGINT)
    event_status = pmd.GetEventStatus(axis)
    if event_status & PMDEventStatus.MOTION_ERROR:
        pmd.RestoreOperatingMode(axis)
    pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
    pmd.Update(axis)

    activity_status = print_axis_state(pmd, axis.value)
    while activity_status.in_motion and not ctrl_c.caught:
        activity_status = print_axis_state(pmd, axis.value)

    if ctrl_c.caught:
        pmd.SetStopMode(axis, PMDStopMode.ABRUPT_STOP)
        pmd.Update(axis)
        while activity_status.in_motion:
            activity_status = print_axis_state(pmd, axis.value)
        pmd.SetVelocity(axis, velocity)  # stopping zeros velocity, so restore previous value


def execute_move_to_position(axis: PMDAxis, target_position: int) -> int:
    signal_status = pmd.GetSignalStatus(axis)
    limit_mask = PMDSignalStatus.POSITIVE_LIMIT | PMDSignalStatus.NEGATIVE_LIMIT
    if (signal_status & limit_mask) != limit_mask:
        actual_position = pmd.GetActualPosition(axis)
        if ((not (signal_status & PMDSignalStatus.POSITIVE_LIMIT)) and (target_position > actual_position)) or\
           ((not (signal_status & PMDSignalStatus.NEGATIVE_LIMIT)) and (target_position < actual_position)):
            # already at the limit
            print_axis_state(pmd, axis.value)
            return os.EX_OK
    pmd.SetPosition(axis, target_position)
    velocity = pmd.GetVelocity(axis)
    execute_move(axis, velocity)
    return os.EX_OK


def execute_move_to_limit(axis: PMDAxis, direction: str) -> int:
    signal_status = pmd.GetSignalStatus(axis)
    if ((not (signal_status & PMDSignalStatus.POSITIVE_LIMIT)) and (direction == '+')) or \
       ((not (signal_status & PMDSignalStatus.NEGATIVE_LIMIT)) and (direction == '-')):
        # already at the limit
        print_axis_state(pmd, axis.value)
        return os.EX_OK
    profile_mode = pmd.GetProfileMode(axis)
    if profile_mode != PMDProfileMode.VELOCITY_CONTOURING:
        pmd.SetProfileMode(axis, PMDProfileMode.VELOCITY_CONTOURING)
    velocity = pmd.GetVelocity(axis)
    if (velocity > 0 and direction == '-') or (velocity < 0 and direction == '+'):
        pmd.SetVelocity(axis, -velocity)
    event = PMDEvent.POSITIVE_LIMIT if direction == '+' else PMDEvent.NEGATIVE_LIMIT
    action = pmd.GetEventAction(axis, event)
    if action != PMDAction.ABRUPT_STOP_POSITION_ERROR_CLEAR:
        pmd.SetEventAction(axis, event, PMDAction.ABRUPT_STOP_POSITION_ERROR_CLEAR)
    execute_move(axis, velocity)
    if action != PMDAction.ABRUPT_STOP_POSITION_ERROR_CLEAR:
        pmd.SetEventAction(axis, event, action)
    if profile_mode != PMDProfileMode.VELOCITY_CONTOURING:
        pmd.SetProfileMode(axis, profile_mode)
    pmd.SetVelocity(axis, velocity)
    return os.EX_OK


def move_absolute(axis: PMDAxis, position: str) -> int:
    try:
        absolute_position = int(position)
    except ValueError:
        return bad_param('bad position value', show_usage)
    if absolute_position < -2147483647 or absolute_position > 2147483647:
        return bad_param('position value out of range', show_usage)
    enable_axis(axis)
    result = execute_move_to_position(axis, absolute_position)
    disable_axis(axis)
    return result


def move_relative(axis: PMDAxis, position: str) -> int:
    try:
        relative_position = int(position)
    except ValueError:
        return bad_param('bad position value', show_usage)
    if relative_position < -2147483647 or relative_position > 2147483647:
        return bad_param('position value out of range', show_usage)
    enable_axis(axis)
    actual_position = pmd.GetActualPosition(axis)
    result = execute_move_to_position(axis, actual_position + relative_position)
    disable_axis(axis)
    return result


def move_to_limit(axis: PMDAxis, direction: str) -> int:
    enable_axis(axis)
    result = execute_move_to_limit(axis, direction)
    disable_axis(axis)
    return result


def move_to_index(axis: PMDAxis, direction: str, stop: str = None) -> int:
    action = PMDAction.ABRUPT_STOP
    if stop is not None:
        if stop == 'smooth':
            action = PMDAction.SMOOTH_STOP
        elif stop != 'abrupt':
            return bad_param('bad stop mode', show_usage)
    enable_axis(axis)
    signal_status = pmd.GetSignalStatus(axis)
    if not (signal_status & PMDSignalStatus.ENCODER_INDEX):
        # already at the index position
        disable_axis(axis)
        return os.EX_OK
    breakpoint_value = PMDSignalStatus.ENCODER_INDEX.value << 16
    pmd.SetBreakpointValue(axis, PMDBreakpoint.BREAKPOINT1, breakpoint_value)
    pmd.SetBreakpoint(axis, PMDBreakpoint.BREAKPOINT1, axis, action, PMDTrigger.SIGNAL_STATUS)
    result = execute_move_to_limit(axis, direction)
    pmd.SetBreakpoint(axis, PMDBreakpoint.BREAKPOINT1, axis, PMDAction.NONE, PMDTrigger.NONE)
    disable_axis(axis)
    return result


argc = len(sys.argv)

if argc == 1 or (argc == 2 and sys.argv[1] == '--help'):
    sys.exit(show_usage())

if argc == 2:
    sys.exit(bad_param('missing command parameters', show_usage))

try:
    axis_id = int(sys.argv[1])
except ValueError:
    sys.exit(bad_param('bad axis number', show_usage))
if axis_id < 0 or axis_id > 3:
    sys.exit(bad_param('axis number out of range (0-3)', show_usage))
axis = PMDAxis(axis_id)

velocity = pmd.GetVelocity(axis)
if velocity == 0:
    print('error: Velocity is zero -- use confaxis to fix', file=sys.stderr)
    sys.exit(os.EX_CONFIG)

direction = sys.argv[2][0]
if direction == '@' and argc == 3:
    sys.exit(move_absolute(axis, sys.argv[2][1:]))
if direction != '+' and direction != '-':
    sys.exit(bad_param('unrecognized command parameters', show_usage))

if sys.argv[2][1:] == 'index':
    if argc == 3:
        sys.exit(move_to_index(axis, direction))
    elif argc == 4:
        sys.exit(move_to_index(axis, direction, sys.argv[3]))

if argc != 2:
    sys.exit(bad_param('unrecognized command parameters', show_usage))

if sys.argv[2][1:] == 'limit':
    sys.exit(move_to_limit(axis, direction))

sys.exit(move_relative(axis, sys.argv[2]))
