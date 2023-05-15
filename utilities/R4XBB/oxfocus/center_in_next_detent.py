import sys
from filterwheel import Filterwheel, FW1, FW2, FW3

def show_usage():
    print('''usage: center_in_next_detent''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

fw = Filterwheel(FW2)
fw.center_in_next_detent()
