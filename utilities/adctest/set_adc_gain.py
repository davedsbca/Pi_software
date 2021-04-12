import spidev
import sys

v_range = {
    0x00: (1, '5'),
    0x01: (2, '2.5'),
    0x02: (4, '1.25'),
    0x03: (8, '0.625'),
    0x04: (16, '312.5m'),
    0x05: (32, '156.25m'),
    0x06: (64, '78.125m'),
    0x07: (64, '78.125m')
}

def show_usage():
    print('usage: set_adc_gain <gain>\n  where <gain> is')
    print('    value  mult   full scale input voltage')
    for g, v in v_range.items():
        print(f'    {g:#04x} = x {v[0]:<2} = +/- {v[1]}V')
  
if len(sys.argv) != 2:
    show_usage()
    sys.exit()

gain = int(sys.argv[1], 0)
if gain < 0x00 or gain > 0x07:
    show_usage()
    sys.exit()

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

response = spi.xfer([0x2c, gain])
print(f'gain is now {gain:#04x} = ', end='')
m, v = v_range.get(gain, (0, 'unknown'))
if m == 0:
    print(v)
else:
    print(f'x {m:<2} = +/- {v}V')

