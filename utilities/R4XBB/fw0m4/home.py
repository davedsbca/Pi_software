import sys
from filterwheel import Filterwheel, FW1, FW2, FW3

def show_usage():
    print('''usage: home''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

fw = Filterwheel(FW1)
fw.home()
