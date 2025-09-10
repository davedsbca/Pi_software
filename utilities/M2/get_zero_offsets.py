import json
import sys
import time
from PY_Motion.pmd_types import *

from m2 import M2, M2_CONFIG_FILE
from pole import POLE_LENGTH_MM, POLE_USTEPS_PER_MM, POLE_MOTOR_MICROSTEPPING, POLE_MOTOR_STOP_TIME_SECS, POLE_MOTOR_SETTLE_TIME_SECS
POLE_POSITION_ERROR_LIMIT_STEPS = 10

def show_usage():
    print('''usage: get_zero_offsets''')

if len(sys.argv) != 1:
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

pole.mechanical_zero_offset = 0
poleL.mechanical_zero_offset = 0
poleR.mechanical_zero_offset = 0
m2.home()
limits = m2.get_pole_limits()
print(f'            Positive Limit  Negative Limit          Length')
print(f'pole        {limits[1]:14.3f}  {limits[0]:14.3f}  {limits[1]-limits[0]:14.3f}')
print(f'pole_left   {limits[3]:14.3f}  {limits[2]:14.3f}  {limits[3]-limits[2]:14.3f}')
print(f'pole_right  {limits[5]:14.3f}  {limits[4]:14.3f}  {limits[5]-limits[4]:14.3f}')

pmd.SetEventAction(pole.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
old_pole_motion_error_event_action = pmd.GetEventAction(pole.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(pole.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(pole.axis, POLE_POSITION_ERROR_LIMIT_STEPS * POLE_MOTOR_MICROSTEPPING)
pmd.SetEventAction(poleL.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
old_poleL_motion_error_event_action = pmd.GetEventAction(poleL.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleL.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(poleL.axis, POLE_POSITION_ERROR_LIMIT_STEPS * POLE_MOTOR_MICROSTEPPING)
pmd.SetEventAction(poleR.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
old_poleR_motion_error_event_action = pmd.GetEventAction(poleR.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleR.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(poleR.axis, POLE_POSITION_ERROR_LIMIT_STEPS * POLE_MOTOR_MICROSTEPPING)

positive_limit = round(POLE_LENGTH_MM * POLE_USTEPS_PER_MM)
pole.change_position(positive_limit)
poleL.change_position(positive_limit)
poleR.change_position(positive_limit)
wait_for_motion_complete()

print('\nIndex Offsets')
print(f'      pole: {pole.position} ({pole.position / POLE_USTEPS_PER_MM:.3f})')
print(f' pole_left: {poleL.position} ({poleL.position / POLE_USTEPS_PER_MM:.3f})')
print(f'pole_right: {poleR.position} ({poleR.position / POLE_USTEPS_PER_MM:.3f})')

offset = round(4 * POLE_USTEPS_PER_MM)
pole.mechanical_zero_offset = pole.position - offset
poleL.mechanical_zero_offset = poleL.position - offset
poleR.mechanical_zero_offset = poleR.position - offset
print('\nMechanical Zero Offsets')
print(f'      pole: {pole.mechanical_zero_offset} ({pole.mechanical_zero_offset / POLE_USTEPS_PER_MM:.3f})')
print(f' pole_left: {poleL.mechanical_zero_offset} ({poleL.mechanical_zero_offset / POLE_USTEPS_PER_MM:.3f})')
print(f'pole_right: {poleR.mechanical_zero_offset} ({poleR.mechanical_zero_offset / POLE_USTEPS_PER_MM:.3f})\n')

pmd.ClearPositionError(pole.axis)
pmd.Update(pole.axis)
pmd.ClearPositionError(poleL.axis)
pmd.Update(poleL.axis)
pmd.ClearPositionError(poleR.axis)
pmd.Update(poleR.axis)
pole.change_position(pole.mechanical_zero_offset)
poleL.change_position(poleL.mechanical_zero_offset)
poleR.change_position(poleR.mechanical_zero_offset)
wait_for_motion_complete()

pmd.ResetEventStatus(pole.axis, PMDEventStatus.NONE)
pmd.SetEventAction(pole.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.ABRUPT_STOP)
pmd.SetEventAction(pole.axis, PMDEvent.MOTION_ERROR, old_pole_motion_error_event_action)
pmd.SetPositionErrorLimit(pole.axis, 65535)
pmd.ResetEventStatus(poleL.axis, PMDEventStatus.NONE)
pmd.SetEventAction(poleL.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.ABRUPT_STOP)
pmd.SetEventAction(poleL.axis, PMDEvent.MOTION_ERROR, old_poleL_motion_error_event_action)
pmd.SetPositionErrorLimit(poleL.axis, 65535)
pmd.ResetEventStatus(poleR.axis, PMDEventStatus.NONE)
pmd.SetEventAction(poleR.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.ABRUPT_STOP)
pmd.SetEventAction(poleR.axis, PMDEvent.MOTION_ERROR, old_poleR_motion_error_event_action)
pmd.SetPositionErrorLimit(poleR.axis, 65535)

m2.home()
limits = m2.get_pole_limits()
print(f'            Positive Limit  Negative Limit          Length')
print(f'pole        {limits[1]:14.3f}  {limits[0]:14.3f}  {limits[1]-limits[0]:14.3f}')
print(f'pole_left   {limits[3]:14.3f}  {limits[2]:14.3f}  {limits[3]-limits[2]:14.3f}')
print(f'pole_right  {limits[5]:14.3f}  {limits[4]:14.3f}  {limits[5]-limits[4]:14.3f}')
print(f'\npole = {pole.position} ({pole.position  / POLE_USTEPS_PER_MM:.3f})')
print(f'pole_left = {poleL.position} ({poleL.position  / POLE_USTEPS_PER_MM:.3f})')
print(f'pole_right = {poleR.position } ({poleR.position  / POLE_USTEPS_PER_MM:.3f})')
focus, pitch, roll, at_negative_limit, at_positive_limit = m2.get_position()
print(f'focus = {focus:.5f}')
print(f'pitch = {pitch:.5f}')
print(f'roll = {roll:.5f}')
print(f'at_negative_limit = {at_negative_limit}')
print(f'at_positive_limit = {at_positive_limit}')

try:
    with open(M2_CONFIG_FILE, 'rb') as config_file:
        config = json.load(config_file)['m2']
    fan_volts = 10 if int(config['fan_volts']) == 10 else 5
    focus_tolerance = float(config['focus_tolerance'])
    pole_motor_drive_current_amps = float(config['pole']['motor_drive_current'])
    pole_motor_hold_current_amps = float(config['pole']['motor_hold_current'])
    poleL_motor_drive_current_amps = float(config['pole_left']['motor_drive_current'])
    poleL_motor_hold_current_amps = float(config['pole_left']['motor_hold_current'])
    poleR_motor_drive_current_amps = float(config['pole_right']['motor_drive_current'])
    poleR_motor_hold_current_amps = float(config['pole_right']['motor_hold_current'])
except FileNotFoundError:
    fan_volts = 5
    focus_tolerance = 0.001
    pole_motor_drive_current_amps = poleL_motor_drive_current_amps = poleR_motor_drive_current_amps = 1.0
    pole_motor_hold_current_amps = poleL_motor_hold_current_amps = poleR_motor_hold_current_amps = 0.1
with open(M2_CONFIG_FILE, 'w') as config_file:
    config_file.write(json.dumps(
        {'m2': {
            'fan_volts': fan_volts,
            'focus_tolerance': focus_tolerance,
            'pole': {
                'motor_drive_current': pole_motor_drive_current_amps,
                'motor_hold_current': pole_motor_hold_current_amps,
                'mechanical_zero_offset': round(pole.mechanical_zero_offset / POLE_USTEPS_PER_MM, 3)
            },
            'pole_left': {
                'motor_drive_current': poleL_motor_drive_current_amps,
                'motor_hold_current': poleL_motor_hold_current_amps,
                'mechanical_zero_offset': round(poleL.mechanical_zero_offset / POLE_USTEPS_PER_MM, 3)
            },
            'pole_right': {
                'motor_drive_current': poleR_motor_drive_current_amps,
                'motor_hold_current': poleR_motor_hold_current_amps,
                'mechanical_zero_offset': round(poleR.mechanical_zero_offset / POLE_USTEPS_PER_MM, 3)
            },
            'software_limits': {
                'negative_limit': round(max(limits[0], limits[2], limits[4]) + 0.1, 1),
                'positive_limit': round(min(limits[1], limits[3], limits[5]) - 0.1, 1),
                'maximum_tilt': 14240.0
            }
        }}, indent = 4
    ))
