import sys
import time
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *
from motor import MOTOR_CYCLE_TIME_USECS
from shutter import (
    Shutter, SHUTTER_MOTOR_MICROSTEPPING, SHUTTER_STEPS_PER_REV, SHUTTER_MOTOR_STOP_TIME_SECS,
    SHUTTER_VELOCITY_RAW_VALUE, SHUTTER_ACCELERATION_RAW_VALUE
)

USECS_PER_SEC = 1000000

def show_usage():
    print('''usage: shuttertest <open_position> <close_1_position> <close_2_position>
  where <open_position> = -360.0 - 360.0
        <close_1_position> = -360.0 - 360.0
        <close_2_position> = -360.0 - 360.0''')

if len(sys.argv) != 4:
    show_usage()
    sys.exit()

open_position = float(sys.argv[1])
if open_position < -360.0 or open_position > 360.0:
    show_usage()
    sys.exit()
close_1_position = float(sys.argv[2])
if close_1_position < -360.0 or close_1_position > 360.0:
    show_usage()
    sys.exit()
close_2_position = float(sys.argv[3])
if close_2_position < -360.0 or close_2_position > 360.0:
    show_usage()
    sys.exit()

shutter = Shutter()
pmd = shutter._pmd
motor = shutter._motor
axis = motor.axis

velocity_incr = SHUTTER_VELOCITY_RAW_VALUE >> 4
acceleration_incr = SHUTTER_ACCELERATION_RAW_VALUE >> 4
good_velocity = velocity_incr
good_acceleration = acceleration_incr
velocity = velocity_incr
acceleration = acceleration_incr

def steps_per_sec(value: int) -> float:
    return (value * USECS_PER_SEC) / (MOTOR_CYCLE_TIME_USECS * SHUTTER_MOTOR_MICROSTEPPING * 65536)

def not_same(target_position: float, actual_position: float) -> bool:
    return abs(target_position - actual_position) > 1.0

def home_and_close_shutter():
    print('Homing and closing shutter')
    shutter.home()
    target_position = round(close_1_position * SHUTTER_STEPS_PER_REV / 360.0)
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, acceleration_incr)
    pmd.SetVelocity(axis, velocity_incr)
    motor.move_to_position(target_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
    motor.hold_position()

if shutter.position != close_1_position:
    print('Closing shutter')
    target_position = round(close_1_position * SHUTTER_STEPS_PER_REV / 360.0)
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, acceleration_incr)
    pmd.SetVelocity(axis, velocity_incr)
    motor.move_to_position(target_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
    motor.hold_position()

while True: # double speed until failure

    print(f'Moving with v = {steps_per_sec(velocity):9.6f}, a = {steps_per_sec(acceleration):9.6f}')
    time.sleep(2)

    before = shutter.position
    target_position = round(open_position * SHUTTER_STEPS_PER_REV / 360.0)
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, acceleration)
    pmd.SetVelocity(axis, velocity)
    motor.move_to_position(target_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
    motor.hold_position()

    time.sleep(1)
    during = shutter.position
    target_position = round(close_2_position * SHUTTER_STEPS_PER_REV / 360.0)
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, acceleration)
    pmd.SetVelocity(axis, velocity)
    motor.move_to_position(target_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
    motor.hold_position()

    time.sleep(1)
    after = shutter.position
    print(f'before {before:05.1f} during {during:05.1f} after {after:05.1f}')
    if not_same(close_1_position, before) or not_same(open_position, during) or not_same(close_2_position, after):
        break

    before = shutter.position
    target_position = round(open_position * SHUTTER_STEPS_PER_REV / 360.0)
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, acceleration)
    pmd.SetVelocity(axis, velocity)
    motor.move_to_position(target_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
    motor.hold_position()

    time.sleep(1)
    during = shutter.position
    target_position = round(close_1_position * SHUTTER_STEPS_PER_REV / 360.0)
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, acceleration)
    pmd.SetVelocity(axis, velocity)
    motor.move_to_position(target_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
    motor.hold_position()

    time.sleep(1)
    after = shutter.position
    print(f'before {before:05.1f} during {during:05.1f} after {after:05.1f}')
    if not_same(close_2_position, before) or not_same(open_position, during) or not_same(close_1_position, after):
        break

    good_velocity = velocity
    velocity += velocity
    good_acceleration = acceleration
    acceleration += acceleration

home_and_close_shutter()
bad_velocity = velocity
bad_acceleration = acceleration
velocity = (good_velocity + bad_velocity) // 2
acceleration = (good_acceleration + bad_acceleration) // 2

# search for fastest good speed
while velocity - good_velocity > velocity_incr and acceleration - good_acceleration > acceleration_incr:

    print(f'Moving with v = {steps_per_sec(velocity):9.6f}, a = {steps_per_sec(acceleration):9.6f}')
    time.sleep(2)

    before = shutter.position
    target_position = round(open_position * SHUTTER_STEPS_PER_REV / 360.0)
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, acceleration)
    pmd.SetVelocity(axis, velocity)
    motor.move_to_position(target_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
    motor.hold_position()

    time.sleep(1)
    during = shutter.position
    target_position = round(close_2_position * SHUTTER_STEPS_PER_REV / 360.0)
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, acceleration)
    pmd.SetVelocity(axis, velocity)
    motor.move_to_position(target_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
    motor.hold_position()

    time.sleep(1)
    after = shutter.position
    print(f'before {before:05.1f} during {during:05.1f} after {after:05.1f}')
    if not_same(close_1_position, before) or not_same(open_position, during) or not_same(close_2_position, after):
        home_and_close_shutter()
        bad_velocity = velocity
        bad_acceleration = acceleration
        velocity = (good_velocity + bad_velocity) // 2
        acceleration = (good_acceleration + bad_acceleration) // 2
        continue

    before = shutter.position
    target_position = round(open_position * SHUTTER_STEPS_PER_REV / 360.0)
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, acceleration)
    pmd.SetVelocity(axis, velocity)
    motor.move_to_position(target_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
    motor.hold_position()

    time.sleep(1)
    during = shutter.position
    target_position = round(close_1_position * SHUTTER_STEPS_PER_REV / 360.0)
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, acceleration)
    pmd.SetVelocity(axis, velocity)
    motor.move_to_position(target_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(SHUTTER_MOTOR_STOP_TIME_SECS)
    motor.hold_position()

    time.sleep(1)
    after = shutter.position
    print(f'before {before:05.1f} during {during:05.1f} after {after:05.1f}')
    if not_same(close_2_position, before) or not_same(open_position, during) or not_same(close_1_position, after):
        home_and_close_shutter()
        bad_velocity = velocity
        bad_acceleration = acceleration
        velocity = (good_velocity + bad_velocity) // 2
        acceleration = (good_acceleration + bad_acceleration) // 2
        continue

    good_velocity = velocity
    good_acceleration = acceleration
    velocity = (good_velocity + bad_velocity) // 2
    acceleration = (good_acceleration + bad_acceleration) // 2

print(f'Move with v = {steps_per_sec(good_velocity):9.6f}, a = {steps_per_sec(good_acceleration):9.6f}')
