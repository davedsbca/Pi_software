import sys
import time
from m2 import M2
from pole import POLE_LENGTH_MM, POLE_STEPS_PER_MM

def show_usage():
    print('''usage: get_limits''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

m2 = M2()
m2.home()
poleN, poleW, poleE = m2.get_poles()
print('                 Pole N  Pole W  Pole E')

negative_limit = -POLE_LENGTH_MM * POLE_STEPS_PER_MM
poleN.change_position(negative_limit)
poleW.change_position(negative_limit)
poleE.change_position(negative_limit)
while poleN.is_moving or poleW.is_moving or poleE.is_moving:
    time.sleep(0.1)
print(f'Negative Limit:  {(poleN.position / POLE_STEPS_PER_MM ):7.3f} {(poleW.position / POLE_STEPS_PER_MM ):7.3f} {(poleE.position / POLE_STEPS_PER_MM ):7.3f}')
at_negative_limit_N = poleN.at_negative_limit
at_negative_limit_W = poleW.at_negative_limit
at_negative_limit_E = poleE.at_negative_limit

positive_limit = POLE_LENGTH_MM * POLE_STEPS_PER_MM
poleN.change_position(positive_limit)
poleW.change_position(positive_limit)
poleE.change_position(positive_limit)
while poleN.is_moving or poleW.is_moving or poleE.is_moving:
    time.sleep(0.1)
print(f'Positive Limit:  {(poleN.position / POLE_STEPS_PER_MM ):7.3f} {(poleW.position / POLE_STEPS_PER_MM ):7.3f} {(poleE.position / POLE_STEPS_PER_MM ):7.3f}')

if not at_negative_limit_N:
    print('    Pole N failed to reach negative limit')
if not at_negative_limit_W:
    print('    Pole W failed to reach negative limit')
if not at_negative_limit_E:
    print('    Pole E failed to reach negative limit')
if not poleN.at_positive_limit:
    print('    Pole N failed to reach positive limit')
if not poleW.at_positive_limit:
    print('    Pole W failed to reach positive limit')
if not poleE.at_positive_limit:
    print('    Pole E failed to reach positive limit')

poleN.change_position(0)
poleW.change_position(0)
poleE.change_position(0)
while poleN.is_moving or poleW.is_moving or poleE.is_moving:
    time.sleep(0.1)
