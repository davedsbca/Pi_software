import sys
from filterwheel import Filterwheel, FW1, FW2, FW3

def show_usage():
    print('''usage: change_fw_position <filterwheel> <position>
  where <filterwheel> = 1 - 3
        <position> = 0 - 7''')

if len(sys.argv) != 3:
    show_usage()
    sys.exit()

fw = int(sys.argv[1])
position = int(sys.argv[2])
if fw < 1 or fw > 3 or position < 0 or position > 7:
    show_usage()
    sys.exit()

if fw == 1:
    fw = FW1
elif fw == 2:
    fw = FW2
else:
    fw = FW3

fw = Filterwheel(fw)
fw.change_position(position)
