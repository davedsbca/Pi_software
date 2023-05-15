import sys
from filterwheel import Filterwheel, FW1, FW2, FW3

def show_usage():
    print('''usage: change_fw_position <position>
  where <position> = 0 - 9''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

position = int(sys.argv[1])
if position < 0 or position > 9:
    show_usage()
    sys.exit()

fw = Filterwheel(FW2)
fw.change_position(position)
