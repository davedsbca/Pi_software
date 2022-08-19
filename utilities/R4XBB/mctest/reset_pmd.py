from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)
pmd.Reset()

