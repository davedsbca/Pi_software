import sys
import time
from motor import Motor
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *
from filterwheel import (
    FW_MOTOR_DRIVE_CURRENT_AMPS, FW_MOTOR_HOLD_CURRENT_AMPS, FW_MOTOR_MICROSTEPPING,
    FW_FILTER_POSITIONS, FW_STEPS_PER_REV,
    FW_VELOCITY_RAW_VALUE, FW_ACCELERATION_RAW_VALUE
)

FW_STEPS_PER_POSITION = FW_STEPS_PER_REV // FW_FILTER_POSITIONS

def show_usage():
    print('''usage: move_off_detent <filterwheel>
  where <filterwheel> = 1 - 3''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

fw = int(sys.argv[1])
if fw < 1 or fw > 3:
    show_usage()
    sys.exit()

pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)
axis = PMDAxis(fw - 1)
motor = Motor(pmd, axis, FW_MOTOR_DRIVE_CURRENT_AMPS, FW_MOTOR_HOLD_CURRENT_AMPS, FW_MOTOR_MICROSTEPPING)

pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
position = pmd.GetActualPosition(axis)
position += round(FW_STEPS_PER_POSITION / 2 * FW_MOTOR_MICROSTEPPING)
motor.move_to_position(position)
status = pmd.GetActivityStatus(axis)
while status.in_motion:
    status = pmd.GetActivityStatus(axis)
motor.hold_position()
