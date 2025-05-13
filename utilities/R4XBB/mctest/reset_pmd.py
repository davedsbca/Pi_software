from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/pmd', 115200)
pmd.Reset()

