import serial
import sys

def checksum(bytes):
    sum = 0
    for i in bytes:
        sum = sum + i
    return ((sum ^ 0xff) + 1) & 0xff

if len(sys.argv) != 2:
    print('usage: PMDReadIO <address>')
    sys.exit()

mc = serial.Serial('/dev/ttyAMA0', 115200, timeout=0.1)
cmd = [0x00, 0x00, 0x00, 0x83, 0x00, int(sys.argv[1]) & 0xff]
cmd[1] = checksum(cmd)
mc.write(cmd)
result = mc.read(4)
print(f'{int.from_bytes(result[-2:], "big"):#06x}')
