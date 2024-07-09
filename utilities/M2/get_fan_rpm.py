import spidev
import sys

def show_usage():
    print('''usage: get_fan_rpm''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

response = spi.xfer([0x48, 0x00, 0x00, 0x00])
rpm = int.from_bytes(response[-2:], 'big')
print(f'Fan speed = {rpm} rpm')

