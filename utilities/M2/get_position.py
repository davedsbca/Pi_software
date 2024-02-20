import sys
from m2 import M2

def show_usage():
    print('''usage: get_position''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

m2 = M2()
focus, pitch, roll, at_negative_limit, at_positive_limit = m2.get_position()
print(f'focus = {focus}')
print(f'pitch = {pitch}')
print(f'roll = {roll}')
print(f'at_negative_limit = {at_negative_limit}')
print(f'at_positive_limit = {at_positive_limit}')
