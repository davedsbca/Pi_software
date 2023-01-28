import sys
import time
import spidev

def show_usage():
    print('''usage: get_currents''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

READ_REG = 0x10
WRITE_REG = 0x08
OSR_CFG = 0x03
OSR_AVG128 = 0x07
OPMODE_CFG = 0x04
CONV_MODE_MAN = 0x00
SPS_125000 = 0x06
SEQUENCE_CFG = 0x10
SEQ_START = 0x10
SEQ_STOP = 0x00
SEQ_MODE_AUTO = 0x01
AUTO_SEQ_CH_SEL = 0x12

adc = spidev.SpiDev()
adc.open(0, 0)
adc.max_speed_hz = 10000000

adc.xfer([WRITE_REG, AUTO_SEQ_CH_SEL, 0xff])
adc.xfer([WRITE_REG, SEQUENCE_CFG, SEQ_MODE_AUTO])
adc.xfer([WRITE_REG, OPMODE_CFG, CONV_MODE_MAN | SPS_125000])
adc.xfer([WRITE_REG, OSR_CFG, OSR_AVG128])

adc.xfer([WRITE_REG, SEQUENCE_CFG, SEQ_START | SEQ_MODE_AUTO])

time.sleep(0.001)
response = adc.xfer([0x00, 0x00])
value = int.from_bytes(response, byteorder='big')
amps = (6.25 * value) / 0xffff
print(f'null  0x{value:04x} {amps:03.2f}A')

for i in range(8):
    time.sleep(0.001)
    response = adc.xfer([0x00, 0x00])
    value = int.from_bytes(response, byteorder='big')
    amps = (6.25 * value) / 0xffff
    print(f'SLOT{i + 1:02d} 0x{value:04x} {amps:03.2f}A')

adc.xfer([WRITE_REG, SEQUENCE_CFG, SEQ_STOP | SEQ_MODE_AUTO])

adc.close()

dc = spidev.SpiDev()
adc.open(0, 1)
adc.max_speed_hz = 10000000

adc.xfer([WRITE_REG, AUTO_SEQ_CH_SEL, 0x0f])
adc.xfer([WRITE_REG, SEQUENCE_CFG, SEQ_MODE_AUTO])
adc.xfer([WRITE_REG, OPMODE_CFG, CONV_MODE_MAN | SPS_125000])
adc.xfer([WRITE_REG, OSR_CFG, OSR_AVG128])

adc.xfer([WRITE_REG, SEQUENCE_CFG, SEQ_START | SEQ_MODE_AUTO])

time.sleep(0.001)
response = adc.xfer([0x00, 0x00])
value = int.from_bytes(response, byteorder='big')
amps = (6.25 * value) / 0xffff
print(f'null  0x{value:04x} {amps:03.2f}A')

for i in range(4):
    time.sleep(0.001)
    response = adc.xfer([0x00, 0x00])
    value = int.from_bytes(response, byteorder='big')
    amps = (6.25 * value) / 0xffff
    print(f'SLOT{i + 9:02d} 0x{value:04x} {amps:03.2f}A')

adc.xfer([WRITE_REG, SEQUENCE_CFG, SEQ_STOP | SEQ_MODE_AUTO])

adc.close()
