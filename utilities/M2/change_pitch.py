import sys
from m2 import M2
from pole import POLE_USTEPS_PER_MM

def show_usage():
    print('''usage: change_pitch <arcsecs>
  where <arcsecs> = -6000.0 - 6000.0''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

arcsecs = float(sys.argv[1])
if arcsecs < -6000.0 or arcsecs > 6000.0:
    show_usage()
    sys.exit()

m2 = M2()
m2.change_pitch(arcsecs)
pole, poleL, poleR = m2.get_poles()
print(f'pole = {pole.position} ({pole.position  / POLE_USTEPS_PER_MM:.3f})')
print(f'pole_left = {poleL.position} ({poleL.position  / POLE_USTEPS_PER_MM:.3f})')
print(f'pole_right = {poleR.position} ({poleR.position  / POLE_USTEPS_PER_MM:.3f})')
focus, pitch, roll, at_negative_limit, at_positive_limit = m2.get_position()
print(f'focus = {focus:.5f}')
print(f'pitch = {pitch:.5f}')
print(f'roll = {roll:.5f}')
print(f'at_negative_limit = {at_negative_limit}')
print(f'at_positive_limit = {at_positive_limit}')
