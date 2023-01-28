import sys
from smbus2 import SMBus, i2c_msg

EEPROM_SIZE_BYTES = 4096
FILENAME_BLOCK_SIZE_BYTES = 100

def show_usage():
    print('''usage: read_eeprom <slot> [<filename>]
  where <slot> = 1 - 12 or 0 for backplane
        <filename> (optional) = name of file to write EEPROM contents to 
                                instead of original saved file name''')

argc = len(sys.argv)
if argc < 2 or argc > 3:
    show_usage()
    sys.exit()

slot = int(sys.argv[1])
if slot < 0 or slot > 12:
    show_usage()
    sys.exit()

with SMBus(1) as i2c1:
    # make sure backplane has been properly initialized
    if i2c1.read_word_data(0x23, 0x06) != 0xf000:
        i2c1.write_word_data(0x21, 0x02, 0xf000)
        i2c1.write_word_data(0x21, 0x06, 0xe000)
        i2c1.write_word_data(0x22, 0x02, 0xf000)
        i2c1.write_word_data(0x22, 0x06, 0xf000)
        i2c1.write_word_data(0x23, 0x02, 0xffff)
        i2c1.write_word_data(0x23, 0x06, 0xf000)

if slot == 0:
    eeprom_i2c_device_address = 0x51
else:
    eeprom_i2c_device_address = 0x50
    # activate chip select of slot EEEPROM
    i2c1 = SMBus(1)
    i2c1.write_word_data(0x23, 0x02, 0xffff & ~(1 << (slot - 1)))

byte_offset = i2c_msg.write(eeprom_i2c_device_address, b'\x00\x00')
read_bytes = i2c_msg.read(eeprom_i2c_device_address, 2 + FILENAME_BLOCK_SIZE_BYTES)
with SMBus(5) as i2c5:
    i2c5.i2c_rdwr(byte_offset, read_bytes)
    data_length = int.from_bytes(read_bytes.buf[0:2], 'big')
    if data_length > EEPROM_SIZE_BYTES:
        print(f'No EEPROM data detected at slot {slot}')
        sys.exit()
    if argc == 3:
        filename = sys.argv[2]
    else:
        filename = str(read_bytes.buf[2:read_bytes.buf[2:2 + FILENAME_BLOCK_SIZE_BYTES].index(0) + 2], 'ascii')
    byte_offset = i2c_msg.write(eeprom_i2c_device_address, [0, 2 + FILENAME_BLOCK_SIZE_BYTES])
    read_bytes = i2c_msg.read(eeprom_i2c_device_address, data_length)
    i2c5.i2c_rdwr(byte_offset, read_bytes)

with open(filename, 'wb') as data_file:
    data_file.write(bytes(read_bytes))

if slot != 0:
    i2c1.write_word_data(0x23, 0x02, 0xffff)
    i2c1.close()
