import sys
import time
from filterwheel import *
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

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
pmd.WriteIO(4 * axis.value + 2, 0x6666)
pmd.WriteIO(4 * axis.value, 0)
time.sleep(0.004)
pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
position = pmd.GetActualPosition(axis)
position += round(FW_STEPS_PER_POSITION / 2 * MOTOR_MICROSTEPPING)
pmd.SetPosition(axis, position)
pmd.Update(axis)
status = pmd.GetActivityStatus(axis)
while status.in_motion:
    status = pmd.GetActivityStatus(axis)
pmd.WriteIO(4 * axis.value, 3)
pmd.WriteIO(4 * axis.value + 2, 0)

