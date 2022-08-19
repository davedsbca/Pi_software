import serial
import sys


def show_usage():
    print('usage: PMDReadIO <address>')
    print('  where address = 0x00 - 0xff')


def checksum(bytes):
    sum = 0
    for i in bytes:
        sum = sum + i
    return ((sum ^ 0xff) + 1) & 0xff


if len(sys.argv) != 2:
    show_usage()
    sys.exit()

address = int(sys.argv[1], 0)
if address < 0 or address > 0xff:
    show_usage()
    sys.exit()


mc = serial.Serial('/dev/ttyAMA1', 115200, timeout=0.1)
cmd = [0x00, 0x00, 0x00, 0x83, 0x00, address]
cmd[1] = checksum(cmd)
mc.write(cmd)
result = mc.read(4)
print(f'{int.from_bytes(result[-2:], "big"):#06x}')
