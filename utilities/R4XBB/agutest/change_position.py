import sys
from aguwheel import AGUWheel

def show_usage():
    print('''usage: change_position <position>
  where <position> = 0 - 4''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

position = int(sys.argv[1])
if position < 0 or position > 4:
    show_usage()
    sys.exit()

aguw = AGUWheel()
aguw.change_position(position)
