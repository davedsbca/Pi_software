import serial
import sys

mc = serial.Serial('/dev/ttyAMA0', 115200, timeout=0.001)

print('synchronizing with motion processor...', end='', flush=True)
result = bytearray()
attempts = 0
while len(result) == 0 and attempts < 100:
    mc.write([0x0])
    result = mc.read(2)
    attempts = attempts + 1
if attempts == 100:
    print('Unable to communicate with motion processor!')
    sys.exit()
print('complete.')

mc.timeout = 0.1
mc.write([0x00, 0x71, 0x00, 0x8f])
result = mc.read(6)

product_family = result[2] >> 4
product_family = {2: 'Navigator', 3: 'Pilot', 5: 'Magellan', 9: 'ION'}.get(product_family, 'unknown')
motor_type = result[2] & 0x0f
motor_type = {
    1: 'Servo', 3: 'Brushless', 4: 'Microstepping', 5: 'Pulse & Direction',
    8: 'All Motor Types', 9: 'ION - Any Motor Type'
}.get(motor_type, 'unknown')
number_of_axes = result[3] >> 4
number_of_chips = result[3] & 0x03
customization_code = result[4]
product_version = result[5] >> 6
major_fw_version = (result[5] >> 4) & 0x03
minor_fw_version = result[5] & 0x0f

print('Product Family: ' + product_family)
print('Motor Type: ' + motor_type)
print('Number of Axes: %d' % number_of_axes)
print('Number of Chips: %d' % number_of_chips)
print('Customization Code: %d' % customization_code)
print('Product Version: %d' % product_version)
print('Major Firmware Version: %d' % major_fw_version)
print('Minor Firmware Version: %d' % minor_fw_version)
