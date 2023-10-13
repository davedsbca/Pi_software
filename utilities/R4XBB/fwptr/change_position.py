import sys
from filterwheel import Filterwheel, FW1, FW2

def show_usage():
    print('''usage: change_fw_position <filterwheel> <position>
  where <filterwheel> = 1 - 2
        <position> = 0 - 13''')

if len(sys.argv) != 3:
    show_usage()
    sys.exit()

fw = int(sys.argv[1])
position = int(sys.argv[2])
if fw < 1 or fw > 2 or position < 0 or position > 13:
    show_usage()
    sys.exit()

if fw == 1:
    fw = FW1
else:
    fw = FW2

fw = Filterwheel(fw)
fw.change_position(position)
