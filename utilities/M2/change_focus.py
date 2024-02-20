import sys
from m2 import M2

def show_usage():
    print('''usage: change_focus <position>
  where <position> = -9.0 - 9.0''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

position = float(sys.argv[1])
if position < -9.0 or position > 9.0:
    show_usage()
    sys.exit()

m2 = M2()
m2.change_focus(position)
