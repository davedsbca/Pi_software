import sys
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

if len(sys.argv) != 3:
    print('usage: set_pmd_sense <motor>\n  where motor = 1 - 2, sense = 0x0 - 0xffff')
    sys.exit()

motor = int(sys.argv[1])
if motor < 1 or motor > 2:
    print('<motor> must be in range 1 - 2')
    sys.exit()
if not sys.argv[2].startswith('0x'):
    print('<sense> must be a hex value 0x0 - 0xffff')
    sys.exit()
sense = int(sys.argv[2][2:], 16)
if sense < 1 or sense > 0xffff:
    print('<sense> must be in range 0x0 - 0xffff')
    sys.exit()

pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA0', 115200)
axis = PMDAxis(motor - 1)
pmd.SetSignalSense(axis, PMDSignalSense(sense))
