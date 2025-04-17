import sys
import time
from PY_Motion.pmd_types import *

from m2 import M2, M2_CONFIG_FILE
from pole import POLE_LENGTH_MM, POLE_USTEPS_PER_MM, POLE_MOTOR_MICROSTEPPING, POLE_MOTOR_STOP_TIME_SECS, POLE_MOTOR_SETTLE_TIME_SECS
POLE_POSITION_ERROR_LIMIT_STEPS = 10

def show_usage():
    print('''usage: move_to_negative_limits [--hard]''')

args = len(sys.argv)
if args < 1 or args > 2 or (args == 2 and sys.argv[1] != '--hard'):
    show_usage()
    sys.exit()

m2 = M2()
pmd = m2._pmd
poles = pole, poleL, poleR = m2.get_poles()
axes = pole.axis, poleL.axis, poleR.axis

def wait_for_motion_complete():
    pmd.MultiUpdate(PMDAxisMask.AXIS1 | PMDAxisMask.AXIS2 | PMDAxisMask.AXIS3)
    for axis in axes:
        status = pmd.GetActivityStatus(axis)
        while status.in_motion:
            time.sleep(0.1)
            status = pmd.GetActivityStatus(axis)
    time.sleep(POLE_MOTOR_STOP_TIME_SECS)
    for pole in poles:
        pole.hold_position()
    time.sleep(POLE_MOTOR_SETTLE_TIME_SECS)

if args == 2:
    pmd.SetEventAction(pole.axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.NONE)
    old_pole_motion_error_event_action = pmd.GetEventAction(pole.axis, PMDEvent.MOTION_ERROR)
    pmd.SetEventAction(pole.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
    pmd.SetPositionErrorLimit(pole.axis, POLE_POSITION_ERROR_LIMIT_STEPS * POLE_MOTOR_MICROSTEPPING)
    pmd.SetEventAction(poleL.axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.NONE)
    old_poleL_motion_error_event_action = pmd.GetEventAction(poleL.axis, PMDEvent.MOTION_ERROR)
    pmd.SetEventAction(poleL.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
    pmd.SetPositionErrorLimit(poleL.axis, POLE_POSITION_ERROR_LIMIT_STEPS * POLE_MOTOR_MICROSTEPPING)
    pmd.SetEventAction(poleR.axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.NONE)
    old_poleR_motion_error_event_action = pmd.GetEventAction(poleR.axis, PMDEvent.MOTION_ERROR)
    pmd.SetEventAction(poleR.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
    pmd.SetPositionErrorLimit(poleR.axis, POLE_POSITION_ERROR_LIMIT_STEPS * POLE_MOTOR_MICROSTEPPING)

negative_limit = -round(POLE_LENGTH_MM * POLE_USTEPS_PER_MM)
pmd.SetBreakpoint(pole.axis, PMDBreakpoint.BREAKPOINT1, poleR.axis, PMDAction.NONE, PMDTrigger.NONE)
pmd.SetBreakpoint(poleL.axis, PMDBreakpoint.BREAKPOINT1, pole.axis, PMDAction.NONE, PMDTrigger.NONE)
pmd.SetBreakpoint(poleR.axis, PMDBreakpoint.BREAKPOINT1, poleL.axis, PMDAction.NONE, PMDTrigger.NONE)
# move poles to negative limits
pole.position = poleL.position = poleR.position = 0
moving = False
if not pole.at_negative_limit:
    print('moving pole to negative limit')
    pole.change_position(negative_limit)
    moving = True
if not poleL.at_negative_limit:
    print('moving pole_left to negative limit')
    poleL.change_position(negative_limit)
    moving = True
if not poleR.at_negative_limit:
    print('moving pole_right to negative limit')
    poleR.change_position(negative_limit)
    moving = True
if moving:
    wait_for_motion_complete()
if not pole.at_negative_limit:
    print('pole failed to reach negative limit')
if not poleL.at_negative_limit:
    print('pole_left failed to reach negative limit')
if not poleR.at_negative_limit:
    print('pole_right failed to reach negative limit')

if args == 2:
    pmd.ClearPositionError(pole.axis)
    pmd.Update(pole.axis)
    pmd.ClearPositionError(poleL.axis)
    pmd.Update(poleL.axis)
    pmd.ClearPositionError(poleR.axis)
    pmd.Update(poleR.axis)
    pmd.ResetEventStatus(pole.axis, PMDEventStatus.NONE)
    pmd.SetEventAction(pole.axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.ABRUPT_STOP)
    pmd.SetEventAction(pole.axis, PMDEvent.MOTION_ERROR, old_pole_motion_error_event_action)
    pmd.SetPositionErrorLimit(pole.axis, 65535)
    pmd.ResetEventStatus(poleL.axis, PMDEventStatus.NONE)
    pmd.SetEventAction(poleL.axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.ABRUPT_STOP)
    pmd.SetEventAction(poleL.axis, PMDEvent.MOTION_ERROR, old_poleL_motion_error_event_action)
    pmd.SetPositionErrorLimit(poleL.axis, 65535)
    pmd.ResetEventStatus(poleR.axis, PMDEventStatus.NONE)
    pmd.SetEventAction(poleR.axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.ABRUPT_STOP)
    pmd.SetEventAction(poleR.axis, PMDEvent.MOTION_ERROR, old_poleR_motion_error_event_action)
    pmd.SetPositionErrorLimit(poleR.axis, 65535)
