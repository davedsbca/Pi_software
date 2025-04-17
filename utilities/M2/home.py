import sys
from m2 import M2
from pole import POLE_USTEPS_PER_MM


def show_usage():
    print('''usage: home''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

m2 = M2()
pmd = m2._pmd
m2.home()
focus, pitch, roll, at_negative_limit, at_positive_limit = m2.get_position()
print(f'focus = {focus:.5f}')
print(f'pitch = {pitch:.5f}')
print(f'roll = {roll:.5f}')
print(f'at_negative_limit = {at_negative_limit}')
print(f'at_positive_limit = {at_positive_limit}')
limits = m2.get_pole_limits()
print(f'            Positive Limit  Negative Limit          Length')
print(f'pole        {limits[1]:14.3f}  {limits[0]:14.3f}  {limits[1]-limits[0]:14.3f}')
print(f'pole_left   {limits[3]:14.3f}  {limits[2]:14.3f}  {limits[3]-limits[2]:14.3f}')
print(f'pole_right  {limits[5]:14.3f}  {limits[4]:14.3f}  {limits[5]-limits[4]:14.3f}')
pole, poleL, poleR = m2.get_poles()
pole_error = pmd.GetPositionError(pole.axis)
poleL_error = pmd.GetPositionError(poleL.axis)
poleR_error = pmd.GetPositionError(poleR.axis)
print(f'pole = {pole.position} ({pole.position  / POLE_USTEPS_PER_MM:.3f}), error = {pole_error}')
print(f'pole_left = {poleL.position} ({poleL.position  / POLE_USTEPS_PER_MM:.3f}), error = {poleL_error}')
print(f'pole_right = {poleR.position} ({poleR.position  / POLE_USTEPS_PER_MM:.3f}), error = {poleR_error}\n')
