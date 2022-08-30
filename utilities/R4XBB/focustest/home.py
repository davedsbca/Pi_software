import sys
from focus import Focus

def show_usage():
    print('''usage: home''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

focus = Focus()
focus.home()
