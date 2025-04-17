import sys
import time
from PY_Motion.pmd_types import *
from m2 import M2
from motor import MOTOR_CYCLE_TIME_USECS
from pole import (
    POLE_LENGTH_MM, POLE_USTEPS_PER_MM, POLE_MOTOR_MICROSTEPPING,
    POLE_VELOCITY_RAW_VALUE, POLE_ACCELERATION_RAW_VALUE, Pole
)

USECS_PER_SEC = 1000000
ACCEPTABLE_POSITION_ERROR = 3

def show_usage():
    print('''usage: get_max_speed''')

def steps_per_sec(value: int) -> float:
    return (value * USECS_PER_SEC) / (MOTOR_CYCLE_TIME_USECS * POLE_MOTOR_MICROSTEPPING * 65536)

def change_position_patch(self, position: int) -> None:
    pmd = self._pmd
    pmd_lock = pmd.lock
    motor = self._motor
    axis = motor.axis
    with pmd_lock:
        start_position = motor.get_position()
    if start_position == position:
        return
    with pmd_lock:
        pmd.SetAcceleration(axis, self.acceleration_raw_value)
        pmd.SetVelocity(axis, self.velocity_raw_value)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(position)
    self._wait_for_motion_complete()

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

m2 = M2()
pmd = m2._pmd
poleN, poleW, poleE = m2.get_poles()

m2.change_focus(POLE_LENGTH_MM)
positive_limit, _, _, _, at_positive_limit = m2.get_position()
if not at_positive_limit:
    print('failed to reach positive limit')
    sys,exit()
m2.change_focus(-POLE_LENGTH_MM)
negative_limit, _, _, at_negative_limit, _ = m2.get_position()
if not at_negative_limit:
    print('failed to reach negative limit')
    sys,exit()
midpoint = positive_limit - (positive_limit - negative_limit) / 2
offset = (positive_limit - negative_limit) / 4
position = [round((midpoint + offset) * POLE_USTEPS_PER_MM), round((midpoint - offset) * POLE_USTEPS_PER_MM)]
toggle = 0

old_poleN_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleN.axis, PMDEvent.MOTION_ERROR, PMDAction.NONE)
pmd.SetPositionErrorLimit(poleN.axis, ACCEPTABLE_POSITION_ERROR * POLE_MOTOR_MICROSTEPPING)
old_poleW_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleW.axis, PMDEvent.MOTION_ERROR, PMDAction.NONE)
pmd.SetPositionErrorLimit(poleW.axis, ACCEPTABLE_POSITION_ERROR * POLE_MOTOR_MICROSTEPPING)
old_poleE_motion_error_event_action = pmd.GetEventAction(poleN.axis, PMDEvent.MOTION_ERROR)
pmd.SetEventAction(poleE.axis, PMDEvent.MOTION_ERROR, PMDAction.NONE)
pmd.SetPositionErrorLimit(poleE.axis, ACCEPTABLE_POSITION_ERROR * POLE_MOTOR_MICROSTEPPING)

Pole._change_position = change_position_patch
velocity_incr = POLE_VELOCITY_RAW_VALUE >> 4
good_velocity = velocity = POLE_VELOCITY_RAW_VALUE >> 2
acceleration_incr = POLE_ACCELERATION_RAW_VALUE >> 4
good_acceleration = acceleration = POLE_ACCELERATION_RAW_VALUE >> 2

while True: # double speed until failure

    print(f'Moving with v = {steps_per_sec(velocity):9.6f}, a = {steps_per_sec(acceleration):9.6f}')

    poleN.velocity_raw_value = poleW.velocity_raw_value = poleE.velocity_raw_value = velocity
    poleN.acceleration_raw_value = poleW.acceleration_raw_value = poleE.acceleration_raw_value = acceleration
    poleN.change_position(position[toggle])
    poleW.change_position(position[toggle])
    poleE.change_position(position[toggle])
    while poleN.is_moving or poleW.is_moving or poleE.is_moving:
        time.sleep(0.1)

    toggle = 1 - toggle

    errorN = pmd.GetEventStatus(poleN.axis) & PMDEventStatus.MOTION_ERROR
    errorW = pmd.GetEventStatus(poleW.axis) & PMDEventStatus.MOTION_ERROR
    errorE = pmd.GetEventStatus(poleE.axis) & PMDEventStatus.MOTION_ERROR
    if errorN or errorW or errorE:
        break

    good_velocity = velocity
    good_acceleration = acceleration
    velocity += velocity
    acceleration += acceleration

bad_velocity = velocity
bad_acceleration = acceleration
velocity = (good_velocity + bad_velocity) // 2
acceleration = (good_acceleration + bad_acceleration) // 2

# search for fastest good speed
while velocity - good_velocity > velocity_incr and acceleration - good_acceleration > acceleration_incr:

    print(f'Moving with v = {steps_per_sec(velocity):9.6f}, a = {steps_per_sec(acceleration):9.6f}')

    poleN.velocity_raw_value = poleW.velocity_raw_value = poleE.velocity_raw_value = velocity
    poleN.acceleration_raw_value = poleW.acceleration_raw_value = poleE.acceleration_raw_value = acceleration
    poleN.change_position(position[toggle])
    poleW.change_position(position[toggle])
    poleE.change_position(position[toggle])
    while poleN.is_moving or poleW.is_moving or poleE.is_moving:
        time.sleep(0.1)

    toggle = 1 - toggle

    errorN = pmd.GetEventStatus(poleN.axis) & PMDEventStatus.MOTION_ERROR
    errorW = pmd.GetEventStatus(poleW.axis) & PMDEventStatus.MOTION_ERROR
    errorE = pmd.GetEventStatus(poleE.axis) & PMDEventStatus.MOTION_ERROR
    if errorN or errorW or errorE:
        bad_velocity = velocity
        bad_acceleration = acceleration
    else:
        good_velocity = velocity
        good_acceleration = acceleration

    velocity = (good_velocity + bad_velocity) // 2
    acceleration = (good_acceleration + bad_acceleration) // 2

pmd.ResetEventStatus(poleN.axis, PMDEventStatus.NONE)
pmd.SetEventAction(poleN.axis, PMDEvent.MOTION_ERROR, old_poleN_motion_error_event_action)
pmd.SetPositionErrorLimit(poleN.axis, 65535)
pmd.ResetEventStatus(poleW.axis, PMDEventStatus.NONE)
pmd.SetEventAction(poleW.axis, PMDEvent.MOTION_ERROR, old_poleW_motion_error_event_action)
pmd.SetPositionErrorLimit(poleW.axis, 65535)
pmd.ResetEventStatus(poleE.axis, PMDEventStatus.NONE)
pmd.SetEventAction(poleE.axis, PMDEvent.MOTION_ERROR, old_poleE_motion_error_event_action)
pmd.SetPositionErrorLimit(poleE.axis, 65535)

print(f'Max speed is v = {steps_per_sec(good_velocity):9.6f}, a = {steps_per_sec(good_acceleration):9.6f}')
