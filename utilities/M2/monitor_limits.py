import sys
import time
from PY_Motion.pmd_types import *

from m2 import M2

def show_usage():
    print('''usage: monitor_limits''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

m2 = M2()
pmd = m2._pmd
pole, poleL, poleR = m2.get_poles()

print('Type CTRL-C to quit\n')
try:
    while True:
        if pole.at_negative_limit:
            pole_limit = '-'
        elif pole.at_positive_limit:
            pole_limit = '+'
        else:
            pole_limit = ' '
        if poleL.at_negative_limit:
            pole_left_limit = '-'
        elif poleL.at_positive_limit:
            pole_left_limit = '+'
        else:
            pole_left_limit = ' '
        if poleR.at_negative_limit:
            pole_right_limit = '-'
        elif poleR.at_positive_limit:
            pole_right_limit = '+'
        else:
            pole_right_limit = ' '
        print(f'pole: {pole_limit}  pole_left: {pole_left_limit}  pole_right: {pole_right_limit}', end='\r', flush=True)
        time.sleep(0.1)
except KeyboardInterrupt:
    pass

print('\n')
