import sys
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

if len(sys.argv) != 3:
    print('usage: set_motor_control <motor> <value>\n  where motor = 1 - 2, value = 0 - 7')
    sys.exit()

motor = int(sys.argv[1])
if motor < 1 or motor > 2:
    print('<motor> must be in range 1 - 2')
    sys.exit()
value = int(sys.argv[2])
if value < 0 or value > 7:
    print('<value> must be in range 0 - 7')
    sys.exit()

pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA0', 115200)
pmd.WriteIO((motor - 1) * 4, value)
print(f'{pmd.ReadIO((motor - 1) * 4):#010b}')

