import json
import sys
import time
from PY_Motion.pmd_types import *

from m2 import M2, M2_CONFIG_FILE
from pole import POLE_LENGTH_MM, POLE_STEPS_PER_MM, POLE_MOTOR_MICROSTEPPING
POLE_POSITION_ERROR_LIMIT_STEPS = 10

def show_usage():
    print('''usage: get_zero_offsets''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

m2 = M2()
pmd = m2._pmd
poleN, poleW, poleE = m2.get_poles()
poleN.mechanical_zero_offset = 0
poleW.mechanical_zero_offset = 0
poleE.mechanical_zero_offset = 0
m2.home()
limits = m2.get_pole_limits()
print(f'Pole  Positive Limit  Negative Limit          Length')
print(f'   N  {limits[1]:14.3f}  {limits[0]:14.3f}  {limits[1]-limits[0]:14.3f}')
print(f'   W  {limits[3]:14.3f}  {limits[2]:14.3f}  {limits[3]-limits[2]:14.3f}')
print(f'   E  {limits[5]:14.3f}  {limits[4]:14.3f}  {limits[5]-limits[4]:14.3f}')

pmd.SetEventAction(poleN.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
old_poleN_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleN.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(poleN.axis, POLE_POSITION_ERROR_LIMIT_STEPS * POLE_MOTOR_MICROSTEPPING)
pmd.SetEventAction(poleW.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
old_poleW_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleW.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(poleW.axis, POLE_POSITION_ERROR_LIMIT_STEPS * POLE_MOTOR_MICROSTEPPING)
pmd.SetEventAction(poleE.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
old_poleE_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleE.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(poleE.axis, POLE_POSITION_ERROR_LIMIT_STEPS * POLE_MOTOR_MICROSTEPPING)

positive_limit = round(POLE_LENGTH_MM * POLE_STEPS_PER_MM)
poleN.change_position(positive_limit)
poleW.change_position(positive_limit)
poleE.change_position(positive_limit)
while poleN.is_moving or poleW.is_moving or poleE.is_moving:
    time.sleep(0.1)

print('\nIndex Offsets')
print(f'      pole: {poleN.position / POLE_STEPS_PER_MM:.3f}')
print(f' pole_left: {poleW.position / POLE_STEPS_PER_MM:.3f}')
print(f'pole_right: {poleE.position / POLE_STEPS_PER_MM:.3f}')

offset = round(4 * POLE_STEPS_PER_MM)
poleN.mechanical_zero_offset = poleN.position - offset
poleW.mechanical_zero_offset = poleW.position - offset
poleE.mechanical_zero_offset = poleE.position - offset
print('\nMechanical Zero Offsets')
print(f'      pole: {poleN.mechanical_zero_offset / POLE_STEPS_PER_MM:.3f}')
print(f' pole_left: {poleW.mechanical_zero_offset / POLE_STEPS_PER_MM:.3f}')
print(f'pole_right: {poleE.mechanical_zero_offset / POLE_STEPS_PER_MM:.3f}\n')

try:
    with open(M2_CONFIG_FILE, 'rb') as config_file:
        config = json.load(config_file)['m2']
    fan_volts = 10 if int(config['fan_volts']) == 10 else 5
    pole_N_motor_drive_current_amps = float(config['pole']['motor_drive_current'])
    pole_N_motor_hold_current_amps = float(config['pole']['motor_hold_current'])
    pole_W_motor_drive_current_amps = float(config['pole_left']['motor_drive_current'])
    pole_W_motor_hold_current_amps = float(config['pole_left']['motor_hold_current'])
    pole_E_motor_drive_current_amps = float(config['pole_right']['motor_drive_current'])
    pole_E_motor_hold_current_amps = float(config['pole_right']['motor_hold_current'])
except FileNotFoundError:
    pole_N_motor_drive_current_amps = pole_W_motor_drive_current_amps = pole_E_motor_drive_current_amps = 1.0
    pole_N_motor_hold_current_amps = pole_W_motor_hold_current_amps = pole_E_motor_hold_current_amps = 0.1
with open(M2_CONFIG_FILE, 'w') as config_file:
    config_file.write(json.dumps(
        {'m2': {
            'fan_volts': fan_volts,
            'pole': {
                'motor_drive_current': pole_N_motor_drive_current_amps,
                'motor_hold_current': pole_N_motor_hold_current_amps,
                'mechanical_zero_offset': round(poleN.mechanical_zero_offset / POLE_STEPS_PER_MM, 3)
            },
            'pole_left': {
                'motor_drive_current': pole_W_motor_drive_current_amps,
                'motor_hold_current': pole_W_motor_hold_current_amps,
                'mechanical_zero_offset': round(poleW.mechanical_zero_offset / POLE_STEPS_PER_MM, 3)
            },
            'pole_right': {
                'motor_drive_current': pole_E_motor_drive_current_amps,
                'motor_hold_current': pole_E_motor_hold_current_amps,
                'mechanical_zero_offset': round(poleE.mechanical_zero_offset / POLE_STEPS_PER_MM, 3)
            }
        }}, indent = 4
    ))

pmd.ClearPositionError(poleN.axis)
pmd.Update(poleN.axis)
pmd.ClearPositionError(poleW.axis)
pmd.Update(poleW.axis)
pmd.ClearPositionError(poleE.axis)
pmd.Update(poleE.axis)
poleN.change_position(poleN.mechanical_zero_offset)
poleW.change_position(poleW.mechanical_zero_offset)
poleE.change_position(poleE.mechanical_zero_offset)
while poleN.is_moving or poleW.is_moving or poleE.is_moving:
    time.sleep(0.1)

pmd.ResetEventStatus(poleN.axis, PMDEventStatus.NONE)
pmd.SetEventAction(poleN.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.ABRUPT_STOP)
pmd.SetEventAction(poleN.axis, PMDEvent.MOTION_ERROR, old_poleN_motion_error_event_action)
pmd.SetPositionErrorLimit(poleN.axis, 65535)
pmd.ResetEventStatus(poleW.axis, PMDEventStatus.NONE)
pmd.SetEventAction(poleW.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.ABRUPT_STOP)
pmd.SetEventAction(poleW.axis, PMDEvent.MOTION_ERROR, old_poleW_motion_error_event_action)
pmd.SetPositionErrorLimit(poleW.axis, 65535)
pmd.ResetEventStatus(poleE.axis, PMDEventStatus.NONE)
pmd.SetEventAction(poleE.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.ABRUPT_STOP)
pmd.SetEventAction(poleE.axis, PMDEvent.MOTION_ERROR, old_poleE_motion_error_event_action)
pmd.SetPositionErrorLimit(poleE.axis, 65535)

m2.home()
limits = m2.get_pole_limits()
print(f'Pole  Positive Limit  Negative Limit          Length')
print(f'   N  {limits[1]:14.3f}  {limits[0]:14.3f}  {limits[1]-limits[0]:14.3f}')
print(f'   W  {limits[3]:14.3f}  {limits[2]:14.3f}  {limits[3]-limits[2]:14.3f}')
print(f'   E  {limits[5]:14.3f}  {limits[4]:14.3f}  {limits[5]-limits[4]:14.3f}')
print(f'pole = {poleN.position  / POLE_STEPS_PER_MM:.3f}')
print(f'pole_left = {poleW.position  / POLE_STEPS_PER_MM:.3f}')
print(f'pole_right = {poleE.position  / POLE_STEPS_PER_MM:.3f}')
focus, pitch, roll, at_negative_limit, at_positive_limit = m2.get_position()
print(f'focus = {focus:.5f}')
print(f'pitch = {pitch:.5f}')
print(f'roll = {roll:.5f}')
print(f'at_negative_limit = {at_negative_limit}')
print(f'at_positive_limit = {at_positive_limit}')
