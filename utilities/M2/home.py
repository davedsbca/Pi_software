import sys
from m2 import M2

def show_usage():
    print('''usage: home''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

m2 = M2()
m2.home()
