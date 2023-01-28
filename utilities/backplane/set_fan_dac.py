import sys
import spidev

def show_usage():
    print('''usage: set_fac_adc <gain> <volts>
  where <gain> = 1 for 0 - 5V operation
                 2 for 0 - 10V operation
        <volts> = 0.0 - 10.0''')

if len(sys.argv) != 3:
    show_usage()
    sys.exit()

gain = int(sys.argv[1])
if gain < 1 or gain > 2:
    show_usage()
    sys.exit()
volts = float(sys.argv[2])
if volts < 0.0 or volts > 10.0 or (gain == 1 and volts > 5.0):
    show_usage()
    sys.exit()

spi = spidev.SpiDev()
spi.open(0, 2)
spi.max_speed_hz = 10000000

if gain == 1:
    gain = 0b00100000
    volts = round(volts * 4096.0 / 5.0)
else:
    gain = 0b00000000
    volts = round(volts * 4096.0 / 10.0)
if volts == 4096:
    volts = 4095
spi.xfer([0b01010000 | gain | volts >> 8, volts & 0xff])
spi.close()
