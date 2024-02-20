import sys
import spidev

def show_usage():
    print('''usage: get_temps''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

cmd = [0x20, 0x00, 0x00, 0x00]

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

# for IR sensors
# T(deg C) = (Vout - 2.000481) / (0.067242)
# Vout = 0 - 5V


print('Reading temperature sensors...')
response = spi.xfer(cmd)
value = int.from_bytes(response[-2:], 'big')
degC = ((5.0 * value) / 0xffff - 2.000481) * 14.871657595
print(f'IR1 Temp = {degC}\u2103')
cmd[0] = 0x21
response = spi.xfer(cmd)
value = int.from_bytes(response[-2:], 'big')
degC = ((5.0 * value) / 0xffff - 2.000481) * 14.871657595
print(f'IR2 Temp = {degC}\u2103')
cmd[0] = 0x22
response = spi.xfer(cmd)
value = int.from_bytes(response[-2:], 'big')
degC = ((5.0 * value) / 0xffff - 2.000481) * 14.871657595
print(f'IR3 Temp = {degC}\u2103')
cmd[0] = 0x23
response = spi.xfer(cmd)
value = int.from_bytes(response[-2:], 'big')
degC = (500.0 * value) / 0xffff - 273.15
print(f'Mech Board Temp = {degC}\u2103')
cmd[0] = 0x24
response = spi.xfer(cmd)
value = int.from_bytes(response[-2:], 'big')
degC = (500.0 * value) / 0xffff - 273.15
print(f'Truss Node Temp = {degC}\u2103')
cmd[0] = 0x25
response = spi.xfer(cmd)
value = int.from_bytes(response[-2:], 'big')
degC = (500.0 * value) / 0xffff - 273.15
print(f'Mid Truss Air Temp = {degC}\u2103')
