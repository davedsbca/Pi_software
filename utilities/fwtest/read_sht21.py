import sys
from filterwheel import Filterwheel, FW1, FW2

def show_usage():
    print('''usage: read_sht21 <filterwheel>
  where <filterwheel> = 1 - 2''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

fw = int(sys.argv[1])
if fw < 1 or fw > 2:
    show_usage()
    sys.exit()

if fw == 1:
    fw = FW1
else:
    fw = FW2

fw = Filterwheel(fw)
print(f'temperature = {fw.temperature}\u2103')
print(f'relative humidity = {fw.humidity}%')
