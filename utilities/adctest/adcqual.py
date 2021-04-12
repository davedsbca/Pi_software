from collections import defaultdict
import math
import os
import spidev
import sys
import time


if len(sys.argv) < 3 or len(sys.argv) > 4:
    print('usage: adcqual <adc> <seconds> [<data_output_file>]')
    sys.exit()

adc = int(sys.argv[1])
duration = int(sys.argv[2])
data_output_file = None
if len(sys.argv) == 4:
    data_output_file = sys.argv[3]

SPI_COMMAND_READ_ADC = bytes(b'\x20\x00\x00\x00\x00'), bytes(b'\x21\x00\x00\x00\x00'), \
                       bytes(b'\x22\x00\x00\x00\x00'), bytes(b'\x23\x00\x00\x00\x00')
SPI_COMMAND_READ_ADC = SPI_COMMAND_READ_ADC[adc]

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

response = spi.xfer([0x28, 0x00, 0x00])
gain = response[2]
v_range = {
    0: '5V',
    1: '2.5V',
    2: '1.25V',
    3: '0.625V',
    4: '312.5mV',
    5: '156.25mV',
    6: '78.125mV',
    7: '78.125mV'
}.get(gain, 'unknown')
print(f'ADC gain = +/- {v_range} ({gain:#04x})')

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
print(f'ADC samples/second = {sps} ({rate:#04x})')
if v_range == 'unknown' or sps == 'unknown':
    sys.exit()

print(f'Collecting data for {duration} seconds...please wait...')

delay = 1.0 / float(sps)
data = defaultdict(lambda: 0)
samples = 0
endtime = time.monotonic() + duration

while True:
    t0 = time.monotonic()
    if t0 > endtime:
        break
    response = spi.xfer(SPI_COMMAND_READ_ADC)
    value = (response[2] << 16) + (response[3] << 8) + response[4]
    data[value] += 1
    samples += 1
    elapsed = time.monotonic() - t0
    if elapsed < delay:
        time.sleep(delay - elapsed)

print(f'Collected {samples} samples')

lo = min(data)
hi = max(data)
data = dict(sorted(data.items()))
cols, rows = os.get_terminal_size()
bin = [0] * (cols - 1)
bin_size = ((hi - lo) + (cols - 1)) // cols
boundary = lo + bin_size
i = 0
for k,v in data.items():
    while k > boundary or (k == boundary and k != hi):
        boundary += bin_size
        i += 1
    bin[i] += v
        
max_count = max(bin)
rows = max(25, rows // 2)
counts_per_line = max_count / rows
level = max_count - (max_count % rows)
if level == 0:
   level = max_count
if level == max_count:
    level -= counts_per_line
while level >= 0:
    for x in range(cols - 1):
        if bin[x] >= level and bin[x] != 0:
            print('*', end='')
        else:
            print(' ', end='')
    print('')
    level -= counts_per_line

print(f' low sample = {lo:#06x}')
print(f'high sample = {hi:#06x}')
print(f'range = {hi - lo}')
print(f'counts per row = {counts_per_line}')
print(f'bin size = {bin_size}')
print(f'bits of accuracy = {24 - math.ceil(math.log((hi - lo), 2))}')

if data_output_file:
    with open(data_output_file, 'w') as f:
        for k,v in data.items():
            f.write(f'{k}, {v}\n')

