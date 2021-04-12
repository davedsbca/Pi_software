import sys
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

if len(sys.argv) != 2:
    print('usage: get_motor_control <motor>\n  where motor = 1 - 2')
    sys.exit()

motor = int(sys.argv[1])
if motor < 1 or motor > 2:
    print('<motor> must be in range 1 - 2')
    sys.exit()

pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA0', 115200)
print(f'{pmd.ReadIO((motor - 1) * 4):#010b}')

