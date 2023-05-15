import sys
from shutter import Shutter

def show_usage():
    print('''usage: home_shutter''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

shutter = Shutter()
shutter.home()
