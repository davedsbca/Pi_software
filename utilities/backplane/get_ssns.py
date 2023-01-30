import sys
import time
from smbus2 import SMBus

DS2411_POWER_DELAY_SECS = 0.002
W1BUS_SCAN_TIME_SECS = 0.050
BACKPLANE_SSN_CHIPSELECT_BIT = 0b0001000000000000

def show_usage():
    print('''usage: get_ssns''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

i2c1 = SMBus(1)

# make sure backplane has been properly initialized
if i2c1.read_word_data(0x23, 0x06) != 0xf000:
    i2c1.write_word_data(0x21, 0x02, 0xf000)
    i2c1.write_word_data(0x21, 0x06, 0xe000)
    i2c1.write_word_data(0x22, 0x02, 0xf000)
    i2c1.write_word_data(0x22, 0x06, 0xf000)
    i2c1.write_word_data(0x23, 0x02, 0xffff)
    i2c1.write_word_data(0x23, 0x06, 0xf000)

# Make sure no SSN devices have their chip select lines activated
state = i2c1.read_word_data(0x21, 0x02) # check backplane
if not state & BACKPLANE_SSN_CHIPSELECT_BIT: # backplane SSN chip is activated
    i2c1.write_word_data(0x21, 0x02, state | BACKPLANE_SSN_CHIPSELECT_BIT) # deactivate it
state = i2c1.read_word_data(0x23, 0x02) # check slots
if state != 0xffff: # one or more slot SSN chips are activated
    i2c1.write_word_data(0x23, 0x02, 0xffff) # deactivate them

# Make sure the 1-wire bus is properly initialized and there are no active SSN chips on it
with open('/sys/devices/w1_bus_master1/w1_master_search', 'r') as sys_param:
    w1_master_search = int(sys_param.read())
if w1_master_search != 0:
    with open('/sys/devices/w1_bus_master1/w1_master_search', 'w') as sys_param:
        sys_param.write('0')
with open('/sys/devices/w1_bus_master1/w1_master_slaves', 'r') as sys_param:
    w1_master_slaves = sys_param.read()
if not w1_master_slaves.startswith('not found.'):
    with open('/sys/devices/w1_bus_master1/w1_master_remove', 'w') as sys_param:
        for slave in w1_master_slaves.splitlines():
            sys_param.write(slave)

for slot in range(13):

    # activate the chip select line of the appropriate SSN device
    if slot == 0:
        csslot_i2c_device_address = 0x21
        state = i2c1.read_word_data(csslot_i2c_device_address, 0x02)
        i2c1.write_word_data(csslot_i2c_device_address, 0x02, state & ~BACKPLANE_SSN_CHIPSELECT_BIT)
    else:
        csslot_i2c_device_address = 0x23
        i2c1.write_word_data(csslot_i2c_device_address, 0x02, 0xffff & ~(1 << (slot - 1)))

    # give it some time to power up
    time.sleep(DS2411_POWER_DELAY_SECS)

    # trigger a scan of the 1-wire bus
    with open('/sys/devices/w1_bus_master1/w1_master_search', 'w') as sys_param:
        sys_param.write('1')

    # give it some time to scan
    time.sleep(W1BUS_SCAN_TIME_SECS)

    # check if an SSN device was found
    with open('/sys/devices/w1_bus_master1/w1_master_slaves', 'r') as sys_param:
        w1_master_slaves = sys_param.read().rstrip()

    # deactivate the chip select line of the appropriate SSN device
    if slot == 0:
        i2c1.write_word_data(csslot_i2c_device_address, 0x02, state)
    else:
        i2c1.write_word_data(csslot_i2c_device_address, 0x02, 0xffff)

    # give the power some time to drain
    time.sleep(DS2411_POWER_DELAY_SECS)

    if w1_master_slaves != 'not found.':
        # remove the found SSN device from the bus
        with open('/sys/devices/w1_bus_master1/w1_master_remove', 'w') as sys_param:
            sys_param.write(w1_master_slaves)
        # trim off the family ID
        w1_master_slaves = w1_master_slaves[3:]

    if slot == 0:
        print(f'backplane: {w1_master_slaves}')
    else:
        print(f'   Slot{slot:02d}: {w1_master_slaves}')

i2c1.close()
