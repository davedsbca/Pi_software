import json
import sys
import time
from PY_Motion.pmd_types import *

from m2 import M2, M2_CONFIG_FILE
from pole import POLE_LENGTH_MM, POLE_STEPS_PER_MM, POLE_MOTOR_MICROSTEPPING

def show_usage():
    print('''usage: get_zero_offsets''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

m2 = M2()
pmd = M2._pmd
poleN, poleW, poleE = m2.get_poles()
poleN.mechanical_zero_offset = 0
poleW.mechanical_zero_offset = 0
poleE.mechanical_zero_offset = 0
m2.home()

pmd.SetEventAction(poleN.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
old_poleN_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleN.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(poleN.axis, 3 * POLE_MOTOR_MICROSTEPPING)
pmd.SetEventAction(poleW.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
old_poleW_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleW.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(poleW.axis, 3 * POLE_MOTOR_MICROSTEPPING)
pmd.SetEventAction(poleE.axis, PMDEvent.POSITIVE_LIMIT, PMDAction.NONE)
old_poleE_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleE.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(poleE.axis, 3 * POLE_MOTOR_MICROSTEPPING)

positive_limit = POLE_LENGTH_MM * POLE_STEPS_PER_MM
poleN.change_position(positive_limit)
poleW.change_position(positive_limit)
poleE.change_position(positive_limit)
while poleN.is_moving or poleW.is_moving or poleE.is_moving:
    time.sleep(0.1)

offset = round(4.0 * POLE_STEPS_PER_MM)
poleN.mechanical_zero_offset = poleN.position - offset
poleW.mechanical_zero_offset = poleW.position - offset
poleE.mechanical_zero_offset = poleE.position - offset
print('Mechanical Zero Offsets')
print(f'      pole: {poleN.mechanical_zero_offset / POLE_STEPS_PER_MM}')
print(f' pole_left: {poleW.mechanical_zero_offset / POLE_STEPS_PER_MM}')
print(f'pole_right: {poleE.mechanical_zero_offset / POLE_STEPS_PER_MM}')

try:
    with open(M2_CONFIG_FILE, 'rb') as config_file:
        config = json.load(config_file)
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
        {
            'pole': {
                'motor_drive_current': pole_N_motor_drive_current_amps,
                'motor_hold_current': pole_N_motor_hold_current_amps,
                'mechanical_zero_offset': poleN.mechanical_zero_offset / POLE_STEPS_PER_MM
            },
            'pole_left': {
                'motor_drive_current': pole_W_motor_drive_current_amps,
                'motor_hold_current': pole_W_motor_hold_current_amps,
                'mechanical_zero_offset': poleW.mechanical_zero_offset / POLE_STEPS_PER_MM
            },
            'pole_right': {
                'motor_drive_current': pole_E_motor_drive_current_amps,
                'motor_hold_current': pole_E_motor_hold_current_amps,
                'mechanical_zero_offset': poleE.mechanical_zero_offset / POLE_STEPS_PER_MM
            }
        }, indent = 4
    ))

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
