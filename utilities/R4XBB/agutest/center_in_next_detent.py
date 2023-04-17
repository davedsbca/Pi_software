import sys
from aguwheel import AGUWheel

def show_usage():
    print('''usage: center_in_next_detent''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

aguw = AGUWheel()
aguw.center_in_next_detent()
