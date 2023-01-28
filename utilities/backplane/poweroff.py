import sys
import time
from smbus2 import SMBus

def show_usage():
    print('''usage: poweroff <slot>
  where <slot> = 1 - 12''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

slot = int(sys.argv[1])
if slot < 1 or slot > 12:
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

    state = i2c1.read_word_data(0x22, 0x02)
    print(f'read {state:016b}b')
    i2c1.write_word_data(0x22, 0x02, state | (1 << (slot - 1)))
    print(f'wrote {(state | (1 << (slot - 1))):016b}b')
    time.sleep(1)
    i2c1.write_word_data(0x22, 0x02, state)
    print(f'wrote {state:016b}b')
