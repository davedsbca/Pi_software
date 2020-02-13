import serial
import sys

def checksum(bytes):
    sum = 0
    for i in bytes:
        sum = sum + i
    return ((sum ^ 0xff) + 1) & 0xff

if len(sys.argv) != 3:
    print('usage: PMDWriteIO <address> <value>')
    sys.exit()

mc = serial.Serial('/dev/ttyAMA0', 115200, timeout=0.1)
address = int(sys.argv[1]) & 0xff
value = int(sys.argv[2], 0) & 0xffff
cmd = [0x00, 0x00, 0x00, 0x82, 0x00, address, value >> 8, value & 0xff]
cmd[1] = checksum(cmd)
mc.write(cmd)
result = mc.read(2)
