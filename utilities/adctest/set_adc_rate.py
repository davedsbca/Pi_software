import spidev
import sys

sps = {
    0x00: '2.5',
    0x01: '5',
    0x02: '10',
    0x03: '15',
    0x04: '25',
    0x05: '30',
    0x06: '50',
    0x07: '60',
    0x08: '100',
    0x09: '500',
    0x0a: '1000',
    0x0b: '2000',
    0x0c: '3750',
    0x0d: '7500',
    0x0e: '15000',
    0x0f: '30000'
}

def show_usage():
    print('usage: set_adc_rate <rate>\n  where <rate> is')
    print('    value  samples per second')
    for r, s in sps.items():
        print(f'    {r:#04x} = {s}')
  
if len(sys.argv) != 2:
    show_usage()
    sys.exit()

rate = int(sys.argv[1], 0)
if rate < 0x00 or rate > 0x0f:
    show_usage()
    sys.exit()

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

response = spi.xfer([0x3c, rate])
print(f'rate is now {rate:#04x} = {sps.get(rate, "unknown")}')
