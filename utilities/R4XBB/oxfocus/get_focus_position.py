import sys
from focus import Focus

def show_usage():
    print('''usage: get_focus_position''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

focus = Focus()
print(f'position = {focus.position}')
