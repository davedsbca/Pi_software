import sys
from filterwheel import Filterwheel, FW1, FW2, FW3

def show_usage():
    print('''usage: home_fw''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

fw = Filterwheel(FW2)
fw.home()
