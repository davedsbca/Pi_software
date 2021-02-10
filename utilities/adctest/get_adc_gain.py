import datetime
import spidev
import sys
import time

if len(sys.argv) < 2 or len(sys.argv) > 2:
    print('usage: get_adc_gain <samples>')
    sys.exit()

samples = int(sys.argv[1])

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333


while samples > 0:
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
    samples = samples - 1

