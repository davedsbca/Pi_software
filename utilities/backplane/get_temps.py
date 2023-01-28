import sys
import time
import spidev

def show_usage():
    print('''usage: get_temps''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

READ_REG = 0x10
WRITE_REG = 0x08
SYSTEM_STATUS = 0x00
OSR_CFG = 0x03
OSR_AVG128 = 0x07
OPMODE_CFG = 0x04
CONV_MODE_MAN = 0x00
SPS_125000 = 0x06
SEQUENCE_CFG = 0x10
SEQ_MODE_MAN = 0x00
CHANNEL_SEL = 0x11


adc = spidev.SpiDev()
adc.open(0, 1)
adc.max_speed_hz = 10000000

adc.xfer([WRITE_REG, SEQUENCE_CFG, SEQ_MODE_MAN])
adc.xfer([WRITE_REG, OPMODE_CFG, CONV_MODE_MAN | SPS_125000])
adc.xfer([WRITE_REG, OSR_CFG, OSR_AVG128])

adc.xfer([WRITE_REG, CHANNEL_SEL, 0x4])
time.sleep(0.001)
adc.xfer([WRITE_REG, CHANNEL_SEL, 0x5])
time.sleep(0.001)

response = adc.xfer([0x00, 0x00, 0x00])
value = int.from_bytes(response[0:2], byteorder = 'big')
degC = (500.0 * value) / 0xffff - 273.15
print(f' inlet 0x{value:04x} {degC}\u2103')
time.sleep(0.001)

response = adc.xfer([0x00, 0x00, 0x00])
value = int.from_bytes(response[0:2], byteorder = 'big')
degC = (500.0 * value) / 0xffff - 273.15
print(f'outlet 0x{value:04x} {degC}\u2103')

adc.close()
