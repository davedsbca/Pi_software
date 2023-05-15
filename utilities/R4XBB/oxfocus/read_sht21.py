import sys
from filterwheel import Filterwheel, FW1, FW2

def show_usage():
    print('''usage: read_sht21''')

if len(sys.argv) != 1:
    show_usage()
    sys.exit()

fw = Filterwheel(FW1)
print(f'temperature = {fw.temperature}\u2103')
print(f'relative humidity = {fw.humidity}%')
