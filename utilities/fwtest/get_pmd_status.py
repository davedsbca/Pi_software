import sys
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

if len(sys.argv) != 2:
    print('usage: get_pmd_status <motor>\n  where motor = 1 - 2')
    sys.exit()

motor = int(sys.argv[1])
if motor < 1 or motor > 2:
    print('<motor> must be in range 1 - 2')
    sys.exit()

pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA0', 115200)
axis = PMDAxis(motor - 1)
activity = pmd.GetActivityStatus(axis)
print(f'activity = {activity.value:#06x}')
event = pmd.GetEventStatus(axis)
print(f'event = {event.value:#06x}')
signal = pmd.GetSignalStatus(axis)
print(f'signal = {signal.value:#06x}')
