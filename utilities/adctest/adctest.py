import datetime
import spidev
import sys
import time

if len(sys.argv) < 2 or len(sys.argv) > 3:
    print('usage: adctest <samples> [<delay>]')
    sys.exit()

samples = int(sys.argv[1])

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

response = spi.xfer([0x28, 0x00, 0x00])
gain = response[2]
range = {
    0: '5V',
    1: '2.5V',
    2: '1.25V',
    3: '0.625V',
    4: '312.5mV',
    5: '156.25mV',
    6: '78.125mV',
    7: '78.125mV'
}.get(gain, 'unknown')
print(f'ADC gain = {gain:#04x} = +/- {range}')

response = spi.xfer([0x38, 0x00, 0x00])
rate = response[2]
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
}.get(rate, 'unknown')
print(f'ADC samples/second = {rate:#04x} = {sps}')
if range == 'unknown' or sps == 'unknown':
    sys.exit()

if len(sys.argv) == 3:
    delay = float(sys.argv[2])
else:
    delay = 1.0 / float(sps)

while samples > 0:
    t0 = datetime.datetime.utcnow()
    response = spi.xfer([0x20, 0x00, 0x00, 0x00, 0x00])
    adc0 = int.from_bytes(response[-3:], 'big')
    response = spi.xfer([0x21, 0x00, 0x00, 0x00, 0x00])
    adc1 = int.from_bytes(response[-3:], 'big')
    response = spi.xfer([0x22, 0x00, 0x00, 0x00, 0x00])
    adc2 = int.from_bytes(response[-3:], 'big')
    response = spi.xfer([0x23, 0x00, 0x00, 0x00, 0x00])
    adc3 = int.from_bytes(response[-3:], 'big')
    print(f'{t0.isoformat()} {adc0:#08x} {adc1:#08x} {adc2:#08x} {adc3:#08x}')
    if delay != 0.0:
        elapsed = (datetime.datetime.utcnow() - t0).total_seconds()
        if elapsed < delay:
            time.sleep(delay - elapsed)
    samples = samples - 1

