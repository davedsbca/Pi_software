import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from PY_Motion.main import *

if __name__ == '__main__':
    pmd = PMDAxisInterface()
    pmd.SetupAxisInterface_Serial('/dev/ttyAMA0', 115200)
    print('testing GetSignalStatus()...')
    while True:
        for axis in PMDAxis:
            received = pmd.GetSignalStatus(axis)
            print(hex(received.value))
