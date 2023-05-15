import sys
from shutter import Shutter

def show_usage():
    print('''usage: change_shutter_position <position>
  where <position> = -360.0 - 360.0''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

position = float(sys.argv[1])
if position < -360.0 or position > 360.0:
    show_usage()
    sys.exit()

shutter = Shutter()
shutter.change_position(position)
