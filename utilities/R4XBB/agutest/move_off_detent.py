import sys
import time
from motor import Motor
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *
from aguwheel import (
    AW_MOTOR_DRIVE_CURRENT_AMPS, AW_MOTOR_HOLD_CURRENT_AMPS, AW_MOTOR_MICROSTEPPING,
    AW_WHEEL_POSITIONS, AW_STEPS_PER_REV,
    AW_VELOCITY_RAW_VALUE, AW_ACCELERATION_RAW_VALUE
)

AW_STEPS_PER_POSITION = AW_STEPS_PER_REV // AW_WHEEL_POSITIONS

def show_usage():
    print('''usage: move_off_detent''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)
axis = PMDAxis(1)
motor = Motor(pmd, axis, AW_MOTOR_DRIVE_CURRENT_AMPS, AW_MOTOR_HOLD_CURRENT_AMPS, AW_MOTOR_MICROSTEPPING)

pmd.SetAcceleration(axis, AW_ACCELERATION_RAW_VALUE)
pmd.SetVelocity(axis, AW_VELOCITY_RAW_VALUE)
position = motor.get_position()
position += round(AW_STEPS_PER_POSITION / 2)
motor.move_to_position(position)
status = pmd.GetActivityStatus(axis)
while status.in_motion:
    status = pmd.GetActivityStatus(axis)
motor.hold_position()
