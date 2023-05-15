import sys
from aguwheel import AGUWheel

def show_usage():
    print('''usage: home''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

aguw = AGUWheel()
aguw.home()
