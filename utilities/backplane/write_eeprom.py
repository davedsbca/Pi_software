import os
import sys
import time
from smbus2 import SMBus, i2c_msg

EEPROM_SIZE_BYTES = 4096
FILENAME_BLOCK_SIZE_BYTES = 100
PAGE_SIZE_BYTES = 32
PAGE_WRITE_TIME_SECS = 0.005

def show_usage():
    print('''usage: write_eeprom <slot> <filename>
  where <slot> = 1 - 12 or 0 for backplane
        <filename> = name of file to write to eeprom''')

if len(sys.argv) != 3:
    show_usage()
    sys.exit()

slot = int(sys.argv[1])
if slot < 0 or slot > 12:
    show_usage()
    sys.exit()

filename = sys.argv[2]
try:
    with open(filename, 'rb') as eeprom_file:
        file_contents = eeprom_file.read()
except FileNotFoundError:
        print(f'File {filename} not found!')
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

filename = os.path.basename(filename)
filename_length = len(filename)
file_size = len(file_contents)
byte_count = 2 + FILENAME_BLOCK_SIZE_BYTES + file_size
if filename_length > FILENAME_BLOCK_SIZE_BYTES - 2:
    print(f'File name {filename} is too long, must be less than {FILENAME_BLOCK_SIZE_BYTES - 2} characters.')
    sys.exit()
if byte_count > EEPROM_SIZE_BYTES:
    print(f'File {filename} is too big to fit in eeprom.')
    sys.exit()
last_page_bytes_used = byte_count % PAGE_SIZE_BYTES
if last_page_bytes_used:
    byte_count += PAGE_SIZE_BYTES - last_page_bytes_used
rawbytes = bytearray(byte_count)
rawbytes[0] = file_size >> 8
rawbytes[1] = file_size & 0xff
rawbytes[2:filename_length + 2] = filename.encode()
rawbytes[2 + FILENAME_BLOCK_SIZE_BYTES:2 + FILENAME_BLOCK_SIZE_BYTES + file_size] = file_contents

if slot == 0:
    eeprom_i2c_device_address = 0x51
else:
    eeprom_i2c_device_address = 0x50
    # activate chip select of slot EEEPROM
    i2c1 = SMBus(1)
    i2c1.write_word_data(0x23, 0x02, 0xffff & ~(1 << (slot - 1)))

page_offset = 0
offset_bytes = bytearray(2)
with SMBus(5) as i2c5:
    while page_offset < byte_count:
        offset_bytes[0] = page_offset >> 8
        offset_bytes[1] = page_offset & 0xff
        bytes_to_write = offset_bytes + rawbytes[page_offset:page_offset + PAGE_SIZE_BYTES]
        i2c5.i2c_rdwr(i2c_msg.write(eeprom_i2c_device_address, bytes_to_write))
        time.sleep(PAGE_WRITE_TIME_SECS)
        page_offset += PAGE_SIZE_BYTES

if slot != 0:
    i2c1.write_word_data(0x23, 0x02, 0xffff)
    i2c1.close()
