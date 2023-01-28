import sys
from smbus2 import SMBus

def show_usage():
    print('''usage: get_cards_present''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

with SMBus(1) as i2c1:
    state = i2c1.read_word_data(0x20, 0x00)

print(f'read 0b{state:016b}')

for i in range(12):
    print(f'Slot {i + 1:02d}: ', end='')
    if state & (1 << i):
        print('empty')
    else:
        print('occupied')
