import sys
from random import randint
from filterwheel import Filterwheel, MotionError, FW1, FW2, FW3, FW_FILTER_POSITIONS

def show_usage():
    print('''usage: fwtest <filterwheel> <trials>
  where <filterwheel> = 1 - 3
  where <trials> = 1 - 9999''')

if len(sys.argv) != 3:
    show_usage()
    sys.exit()

fw_num = int(sys.argv[1])
trials = int(sys.argv[2])
if fw_num < 1 or fw_num > 3 or trials < 1 or trials > 9999:
    show_usage()
    sys.exit()

if fw_num == 1:
    fw = FW1
if fw_num == 2:
    fw = FW2
else:
    fw = FW3

fw = Filterwheel(fw)
num_positions = FW_FILTER_POSITIONS
print(f'verifying {num_positions} positions of Filterwheel #{fw_num}')
position = fw.position
state = 'in' if fw.in_detent else 'out of'
if position < num_positions:
    print(f'Starting {state} detent at position {position}')
else:
    print(f'Starting {state} detent at unknown position')
error_count = 0
for i in range(0, num_positions):
    position = (position + 1) % num_positions
    print(f'Moving to position {position}')
    try:
        fw.change_position(position)
    except MotionError as ex:
        print(ex.message)
        error_count += 1
if error_count == 0:
    print('SUCCESS!!!')
else:
    print(f'{error_count} FAILURES DETECTED')

position_errors = [[0] * num_positions for i in range(num_positions)]
errors_total = 0
detent_misses = [[0] * num_positions for i in range(num_positions)]
misses_total = 0
trial = 0
print(f'Beginning {trials} trials of random positioning')
while trials > 0:
    trial = trial + 1
    move_from = fw.position
    if move_from >= num_positions:
        move_from = 0
    move_to = (move_from + randint(1, num_positions - 1)) % num_positions
    print(f'  trial #{trial}: position = {move_to} ', end='\r', flush=True)
    try:
        fw.change_position(move_to)
    except MotionError as ex:
        print(ex.message)
        if 'detent' in ex.message:
            detent_misses[move_from][move_to] += 1
            misses_total += 1
        else:
            position_errors[move_from][move_to] += 1
            errors_total += 1
    trials = trials - 1
print(' ' * 40)

print('\n')
print('Position errors:                                                             Detent misses:')
print('                                          To                                                                           To')
print('          0', end='')
for i in range(1, num_positions):
    print(f'   {i:2}', end='')
print('           0', end='')
for i in range(1, num_positions):
    print(f'   {i:2}', end='')
print('')
for i in range(0, num_positions):
    if i == 6:
        print('From 6', end='')
    else:
        print(f'    {i:2}', end='')
    for j in range(0, num_positions):
        if j == i:
            print('    X', end='')
        else:
            print(f' {position_errors[i][j]:4}', end='')
    if i == 6:
        print(' From 6', end='')
    else:
        print(f'     {i:2}', end='')
    for j in range(0, num_positions):
        if j == i:
            print('    X', end='')
        else:
            print(f' {detent_misses[i][j]:4}', end='')
    print('')
print(f'\nTotal: {errors_total:4}                                                                  Total: {misses_total:4}\n')
