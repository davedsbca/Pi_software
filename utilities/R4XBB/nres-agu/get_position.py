import sys
from aguwheel import AGUWheel

def show_usage():
    print('''usage: get_position ''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

aguw = AGUWheel()
print(f'position = {aguw.position}')
