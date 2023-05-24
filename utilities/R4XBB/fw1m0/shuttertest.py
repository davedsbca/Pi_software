import sys
import time
from shutter import Shutter

def show_usage():
    print('''usage: shuttertest <open_position> <close_1_position> <close_2_position> <trials>
  where <open_position> = -360.0 - 360.0
        <close_1_position> = -360.0 - 360.0
        <close_2_position> = -360.0 - 360.0
        <trials> = 1 - 1000''')

if len(sys.argv) != 5:
    show_usage()
    sys.exit()

open_position = float(sys.argv[1])
if open_position < -360.0 or open_position > 360.0:
    show_usage()
    sys.exit()
close_1_position = float(sys.argv[2])
if close_1_position < -360.0 or close_1_position > 360.0:
    show_usage()
    sys.exit()
close_2_position = float(sys.argv[3])
if close_2_position < -360.0 or close_2_position > 360.0:
    show_usage()
    sys.exit()
trials = int(sys.argv[4])
if trials < 1 or trials > 1000:
    show_usage()
    sys.exit()

shutter = Shutter()

if shutter.position != close_1_position:
    print('Closing shutter')
    shutter.change_position(close_1_position)
    time.sleep(2)

trial = 0
while trials:
    trial += 1
    before = shutter.position
    shutter.change_position(open_position)
    during = shutter.position
    time.sleep(1)
    if abs(before - close_1_position) < 5.0:
        shutter.change_position(close_2_position)
    else:
        shutter.change_position(close_1_position)
    after = shutter.position
    time.sleep(1)

    print(f'trial {trial:4d}: before {before:05.1f} during {during:05.1f} after {after:05.1f}')
    trials -= 1