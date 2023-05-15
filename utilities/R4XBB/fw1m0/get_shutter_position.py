import sys
from shutter import Shutter

def show_usage():
    print('''usage: get_shutter_position''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

shutter = Shutter()
print(f'position = {shutter.position}')
