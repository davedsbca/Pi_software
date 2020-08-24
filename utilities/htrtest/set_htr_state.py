import spidev
import sys

def show_usage():
    print('usage: set_htr_state on | off')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

state = sys.argv[1]
if state == 'on':
    state = 1
elif state == 'off':
    state = 0
else:
    show_usage()
    sys.exit()

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

spi.xfer([0x07, state])
