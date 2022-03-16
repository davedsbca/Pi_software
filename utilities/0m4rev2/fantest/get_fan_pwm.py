import spidev
import sys

def show_usage():
    print('''usage: get_fan_pwm <fan>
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

response = spi.xfer([0x50 + fan, 0x00, 0x00])
print(f'Fan {fan} PWM = {response[2]:#04x}')
