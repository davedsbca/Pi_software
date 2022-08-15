import sys
from filterwheel import Filterwheel, FW1, FW2, FW3

def show_usage():
    print('''usage: center_in_next_detent <filterwheel>
  where <filterwheel> = 1 - 3''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

fw = int(sys.argv[1])
if fw < 1 or fw > 3:
    show_usage()
    sys.exit()

if fw == 1:
    fw = FW1
elif fw == 2:
    fw = FW2
else:
    fw = FW3

fw = Filterwheel(fw)
fw.center_in_next_detent()
