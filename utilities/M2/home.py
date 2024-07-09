import sys
from m2 import M2
from pole import POLE_STEPS_PER_MM


def show_usage():
    print('''usage: home''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

m2 = M2()
m2.home()
limits = m2.get_pole_limits()
print(f'Pole  Positive Limit  Negative Limit          Length')
print(f'   N  {limits[1]:14.3f}  {limits[0]:14.3f}  {limits[1]-limits[0]:14.3f}')
print(f'   W  {limits[3]:14.3f}  {limits[2]:14.3f}  {limits[3]-limits[2]:14.3f}')
print(f'   E  {limits[5]:14.3f}  {limits[4]:14.3f}  {limits[5]-limits[4]:14.3f}')
poleN, poleW, poleE = m2.get_poles()
print(f'\npole = {poleN.position  / POLE_STEPS_PER_MM:.3f}')
print(f'pole_left = {poleW.position  / POLE_STEPS_PER_MM:.3f}')
print(f'pole_right = {poleE.position  / POLE_STEPS_PER_MM:.3f}')
focus, pitch, roll, at_negative_limit, at_positive_limit = m2.get_position()
print(f'focus = {focus:.5f}')
print(f'pitch = {pitch:.5f}')
print(f'roll = {roll:.5f}')
print(f'at_negative_limit = {at_negative_limit}')
print(f'at_positive_limit = {at_positive_limit}')
