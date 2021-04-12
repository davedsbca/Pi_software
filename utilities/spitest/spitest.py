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

test_dword = random.sample(range(256), 4)

print('Testing CMD_SETDWORD...')
request = [0x8C] + test_dword
print(' =>',', '.join(f'0x{n:02x}' for n in request))
spi.xfer(request)

print('Testing CMD_GETDWORD...')
print(' => 0x88, 0x00')
response = spi.xfer([0x88, 0x00, 0x00, 0x00, 0x00, 0x00])
retrieved_dword = response[2:]
response = ', '.join(f'0x{n:02x}' for n in response[2:])
print(f" <= {response}")

if retrieved_dword == test_dword:
    print('\n******* TEST PASSED ******   SPI BUS IS GOOD!!!')
else:
    print('\n^^^^^^  TEST FAILED ^^^^^^   SPI BUS IS BAD...')
