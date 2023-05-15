import sys
from focus import Focus

def show_usage():
    print('''usage: change_focus_position <position>
  where <position> = -50.0 - 50.0''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

position = float(sys.argv[1])
if position < -50.0 or position > 50.0:
    show_usage()
    sys.exit()

focus = Focus()
focus.change_position(position)
