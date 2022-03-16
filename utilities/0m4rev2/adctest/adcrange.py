import datetime
import signal
import spidev
import sys
import time


class SignalCatcher:

    def __init__(self, signal_to_catch):
        self.signal_to_catch = signal_to_catch
        self.caught = False
        signal.signal(signal_to_catch, self.handle_signal)

    def handle_signal(self, signum, frame):
        signal.signal(self.signal_to_catch, signal.SIG_DFL)
        self.caught = True


SPI_COMMAND_READ_ADC = bytes(b'\x20\x00\x00\x00\x00'), bytes(b'\x21\x00\x00\x00\x00'), \
                       bytes(b'\x22\x00\x00\x00\x00'), bytes(b'\x23\x00\x00\x00\x00')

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

print('Type CTRL+C to quit\n')
print('                                 ADC 0             ADC 1             ADC 2             ADC 3')
print('                              min      max      min      max      min      max      min      max')

ctrl_c = SignalCatcher(signal.SIGINT)
delay = 1.0 / float(sps)
adc = [0, 0, 0, 0]
hi = [0, 0, 0, 0]
lo = [0xffffff, 0xffffff, 0xffffff, 0xffffff]

start = datetime.datetime.utcnow()

while not ctrl_c.caught:
    t0 = datetime.datetime.utcnow()
    for i in range(4):
        response = spi.xfer(SPI_COMMAND_READ_ADC[i])
        adc[i] = (response[2] << 16) + (response[3] << 8) + response[4]
    print(f'{t0.isoformat()}', end='')
    for i in range(4):
        value = adc[i]
        if value > hi[i]:
            hi[i] = value
        if value < lo[i]:
            lo[i] = value
        print(f' {lo[i]:#08x} {hi[i]:#08x}', end='')
    print('', end='\r', flush=True)
    if delay != 0.0:
        elapsed = (datetime.datetime.utcnow() - t0).total_seconds()
        if elapsed < delay:
            time.sleep(delay - elapsed)

print('')
print('     difference     ', end='')
for i in range(4):
    span = hi[i] - lo[i]
    print(f' {span:17}', end='')
print('')
print(f'{datetime.datetime.utcnow() - start} elapsed')

