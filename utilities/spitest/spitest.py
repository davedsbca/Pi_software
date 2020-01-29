import spidev
import random

spi = spidev.SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333

print('Testing CMD_GETVERSION...')
print(' => 0x80, 0x00')
response = spi.xfer([0x80, 0x00, 0x00, 0x00, 0x00])
response = ', '.join(f'0x{n:02x}' for n in response[2:])
print(f" <= {response}")

print('Testing CMD_GETDWORD...')
print(' => 0x88, 0x00')
response = spi.xfer([0x88, 0x00, 0x00, 0x00, 0x00, 0x00])
response = ', '.join(f'0x{n:02x}' for n in response[2:])
print(f" <= {response}")

print('Testing CMD_SETDWORD...')
request = [0x8C] + random.sample(range(256), 4)
print(' =>',', '.join(f'0x{n:02x}' for n in request))
spi.xfer(request)

print('Testing CMD_GETDWORD...')
print(' => 0x88, 0x00')
response = spi.xfer([0x88, 0x00, 0x00, 0x00, 0x00, 0x00])
response = ', '.join(f'0x{n:02x}' for n in response[2:])
print(f" <= {response}")
