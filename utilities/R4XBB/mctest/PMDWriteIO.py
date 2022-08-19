import serial
import sys


def show_usage():
    print('usage: PMDWriteIO <address> <value>')
    print('  where address = 0x00 - 0xff')
    print('        value = 0x0000 - 0xffff')


def checksum(bytes):
    sum = 0
    for i in bytes:
        sum = sum + i
    return ((sum ^ 0xff) + 1) & 0xff


if len(sys.argv) != 3:
    show_usage()
    sys.exit()

address = int(sys.argv[1], 0)
if address < 0 or address > 0xff:
    show_usage()
    sys.exit()

value = int(sys.argv[2], 0)
if value < 0 or value > 0xffff:
    show_usage()
    sys.exit()

mc = serial.Serial('/dev/ttyAMA1', 115200, timeout=0.1)
cmd = [0x00, 0x00, 0x00, 0x82, 0x00, address, value >> 8, value & 0xff]
cmd[1] = checksum(cmd)
mc.write(cmd)
result = mc.read(2)
