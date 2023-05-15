import sys
from focus import Focus

def show_usage():
    print('''usage: get_focus_status''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

focus = Focus()
position, negative_limit, positive_limit = focus.get_status()
print(f'position = {position}')
print(f'negative_limit = {negative_limit}')
print(f'positive_limit = {positive_limit}')
