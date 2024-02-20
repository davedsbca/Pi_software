import sys
from m2 import M2

def show_usage():
    print('''usage: change_pitch <arcsecs>
  where <arcsecs> = -6000.0 - 6000.0''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

arcsecs = float(sys.argv[1])
if arcsecs < -6000.0 or arcsecs > 6000.0:
    show_usage()
    sys.exit()

m2 = M2()
m2.change_pitch(arcsecs)
