import spidev
import sys

def show_usage():
    print('usage: get_htr_state')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

response = spi.xfer([0x03, 0x00, 0x00])
print(f'Heater {"on" if response[2] else "off"}')
