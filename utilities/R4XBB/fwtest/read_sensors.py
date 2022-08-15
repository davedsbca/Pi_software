import sys
import spidev

def show_usage():
    print('''usage: read_sensors <filterwheel>
  where <filterwheel> = 1 - 3''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

fw = int(sys.argv[1])
if fw < 1 or fw > 3:
    show_usage()
    sys.exit()

if fw == 1:
    cmd = [0x61, 0x00, 0x00]
elif fw == 2:
    cmd = [0x62, 0x00, 0x00]
else:
    cmd = [0x63, 0x00, 0x00]

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

print('Reading position sensors...')
print(f' => 0x{cmd[0]:02x}, 0x{cmd[1]:02x}')
response = spi.xfer(cmd)
print(f' <= 0x{response[2]:02x}')

