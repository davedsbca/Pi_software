import spidev
import sys

def show_usage():
    print('''usage: get_fan_tac <fan>
  where <fan> = 1 - 3''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

fan = int(sys.argv[1])
if fan < 1 or fan > 3:
    show_usage()
    sys.exit()

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

response = spi.xfer([0x48 + fan, 0x00, 0x00, 0x00])
tac = int.from_bytes(response[-2:], 'big')
if tac > 0:
    rpm = round(3000000.0 / tac)
else:
    rpm = 0
print(f'Fan {fan} TAC = {tac:#06x}  ({rpm}rpm)')
