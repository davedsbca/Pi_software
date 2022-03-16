import sys
import time
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *
from filterwheel import *

MOTOR_CURRENT_RANGE = MOTOR_CURRENT_MAX - MOTOR_CURRENT_MIN
MOTOR_DRIVE_CURRENT_RAW_VALUE = int(((MOTOR_DRIVE_CURRENT_AMPS - MOTOR_CURRENT_MIN) * 0xFFFF) / MOTOR_CURRENT_RANGE)
MOTOR_HOLD_CURRENT_RAW_VALUE = int(((MOTOR_HOLD_CURRENT_AMPS - MOTOR_CURRENT_MIN) * 0xFFFF) / MOTOR_CURRENT_RANGE)

def show_usage():
    print('''usage: move_off_detent <filterwheel>
  where <filterwheel> = 1 - 2''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

fw = int(sys.argv[1])
if fw < 1 or fw > 2:
    show_usage()
    sys.exit()

pmd = PMDAxisInterface()
axis = PMDAxis(fw - 1)
pmd.SetupAxisInterface_Serial('/dev/ttyAMA0', 115200)
pmd.WriteIO(MOTOR_CURRENT_IO_BASE_ADDR + 4 * axis.value, MOTOR_DRIVE_CURRENT_RAW_VALUE)
pmd.WriteIO(MOTOR_CONTROL_IO_BASE_ADDR + 4 * axis.value, MOTOR_ENABLED_NOT_RESET)
time.sleep(0.3)
pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
position = pmd.GetActualPosition(axis)
position += round(FW_STEPS_PER_POSITION / 2 * MOTOR_MICROSTEPPING)
pmd.SetPosition(axis, position)
pmd.Update(axis)
status = pmd.GetActivityStatus(axis)
while status.in_motion:
    status = pmd.GetActivityStatus(axis)
pmd.WriteIO(MOTOR_CURRENT_IO_BASE_ADDR + 4 * axis.value, MOTOR_HOLD_CURRENT_RAW_VALUE)
if MOTOR_HOLD_CURRENT_AMPS == 0.0:
    pmd.WriteIO(MOTOR_CONTROL_IO_BASE_ADDR + 4 * axis.value, MOTOR_DISABLED_AND_RESET)

