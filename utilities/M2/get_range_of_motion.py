import sys
import time
from PY_Motion.pmd_types import *
from m2 import M2
from pole import POLE_LENGTH_MM, POLE_USTEPS_PER_MM, POLE_MOTOR_MICROSTEPPING

ACCEPTABLE_POSITION_ERROR = 3

def show_usage():
    print('''usage: get_range_of_motion''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

m2 = M2()
pmd = m2._pmd
poleN, poleW, poleE = m2.get_poles()

print('moving to positive limit...')
m2.change_focus(POLE_LENGTH_MM)
positive_limit, _, _, _, at_positive_limit = m2.get_position()
if not at_positive_limit:
    print('failed to reach positive limit')
    sys,exit()
print(f'positive limit = {positive_limit:.3f}')
print('moving to negative limit...')
m2.change_focus(-POLE_LENGTH_MM)
negative_limit, _, _, at_negative_limit, _ = m2.get_position()
if not at_negative_limit:
    print('failed to reach negative limit')
    sys,exit()
print(f'negative limit = {negative_limit:.3f}')
midpoint = positive_limit - (positive_limit - negative_limit) / 2
print(f'moving to midpoint {midpoint:.3f}...')
m2.change_focus(midpoint)

old_poleN_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleN.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(poleN.axis, ACCEPTABLE_POSITION_ERROR * POLE_MOTOR_MICROSTEPPING)
old_poleW_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleW.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(poleW.axis, ACCEPTABLE_POSITION_ERROR * POLE_MOTOR_MICROSTEPPING)
old_poleE_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleE.axis, PMDEvent.MOTION_ERROR, PMDAction.ABRUPT_STOP)
pmd.SetPositionErrorLimit(poleE.axis, ACCEPTABLE_POSITION_ERROR * POLE_MOTOR_MICROSTEPPING)

max_pitch = 0.0
max_roll = 0.0
errorN = errorW = errorE = False
at_positive_limit = at_negative_limit = False
offset = round(POLE_USTEPS_PER_MM * 2.5)
positions = [poleN.position, poleW.position + offset, poleE.position - offset]

print('starting with 2.5mm offset')

while not (errorN or errorW or errorE or at_positive_limit or at_negative_limit):
    for i in range(3):
        poleN.change_position(positions[0])
        poleW.change_position(positions[1])
        poleE.change_position(positions[2])
        while poleN.is_moving or poleW.is_moving or poleE.is_moving:
            time.sleep(0.1)
        errorN = pmd.GetEventStatus(poleN.axis) & PMDEventStatus.MOTION_ERROR
        errorW = pmd.GetEventStatus(poleW.axis) & PMDEventStatus.MOTION_ERROR
        errorE = pmd.GetEventStatus(poleE.axis) & PMDEventStatus.MOTION_ERROR
        if errorN or errorW or errorE:
            print('MAXIMUM ERROR DETECTED -- STOPPING')
            break
        _, pitch, roll, at_negative_limit, at_positive_limit = m2.get_position()
        if pitch < 0:
            pitch = -pitch
        if pitch > max_pitch:
            max_pitch = pitch
        if roll < 0:
            roll = -roll
        if roll > max_roll:
            max_roll = roll
        if at_positive_limit or at_negative_limit:
            print('PHYSICAL LIMIT DETECTED -- STOPPING')
            break
        positions.append(positions.pop(0))
    positions[1] += 1
    positions[2] -= 1

print(f'max_pitch = {max_pitch}, max_roll = {max_roll}')

pmd.ResetEventStatus(poleN.axis, PMDEventStatus.NONE)
pmd.SetEventAction(poleN.axis, PMDEvent.MOTION_ERROR, old_poleN_motion_error_event_action)
pmd.SetPositionErrorLimit(poleN.axis, 65535)
pmd.ResetEventStatus(poleW.axis, PMDEventStatus.NONE)
pmd.SetEventAction(poleW.axis, PMDEvent.MOTION_ERROR, old_poleW_motion_error_event_action)
pmd.SetPositionErrorLimit(poleW.axis, 65535)
pmd.ResetEventStatus(poleE.axis, PMDEventStatus.NONE)
pmd.SetEventAction(poleE.axis, PMDEvent.MOTION_ERROR, old_poleE_motion_error_event_action)
pmd.SetPositionErrorLimit(poleE.axis, 65535)

poleN.change_position(0)
poleW.change_position(0)
poleE.change_position(0)
while poleN.is_moving or poleW.is_moving or poleE.is_moving:
    time.sleep(0.1)
