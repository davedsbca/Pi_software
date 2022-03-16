import spidev
import sys

def show_usage():
    print('''usage: set_fan_vdc <fan> <setting>
  where <fan> = 1 - 3
        <setting> = 0x00 - 0xff''')

if len(sys.argv) != 3:
    show_usage()
    sys.exit()

fan = int(sys.argv[1])
if fan < 1 or fan > 3:
    show_usage()
    sys.exit()

vdc = int(sys.argv[2], 0)
if vdc < 0 or vdc > 0xff:
    show_usage()
    sys.exit()

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

spi.xfer([0x44 + fan, vdc])
response = spi.xfer([0x40 + fan, 0x00, 0x00])
print(f'Fan {fan} VDC = {response[2]:#04x}')
