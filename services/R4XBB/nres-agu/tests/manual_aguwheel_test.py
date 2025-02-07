import sys
import json
import requests
import time
from random import randint

trials = 1000

args = len(sys.argv)
if args < 2 or args > 3:
    print(f'usage: manual_aguwheel_test <hostnamename> [<trials>]\n  where trials = 1 - 9999 (default {trials})')
    sys.exit()

hostname = sys.argv[1]
if args == 3:
    trials = int(sys.argv[2])
    if trials < 1 or trials > 9999:
        print('<trials> must be in range 1 - 9999')
        sys.exit()


def http_get(url):
    response = requests.get(f'http://{hostname}/{url}')
    if response.status_code != 200:
        print(f'ERROR: Received HTTP error {response.status_code}')
        sys.exit()
    return json.loads(response.text)


def http_put(url, body):
    response = requests.put(f'http://{hostname}/{url}', json=body)
    if response.status_code == 409:
        print('ERROR: something else is already moving the wheel!')
        sys.exit()
    if response.status_code != 200:
        print(f'ERROR: Received HTTP error {response.status_code}')
        sys.exit()
    return json.loads(response.text)

AGU_POSITION_VALUES = {0b0000: -1, 0b0001: 4, 0b0010: 3, 0b1000: 1, 0b1001: 2, 0b1111: 0}

def decode_position_error_value(value):
    dt = 'H' if value & 64 else 'L'
    p8 = 'H' if value & 8 else 'L'
    p4 = 'H' if value & 4 else 'L'
    p2 = 'H' if value & 2 else 'L'
    p1 = 'H' if value & 1 else 'L'
    pos = AGU_POSITION_VALUES.get(value & 0x0F, '???')
    return f'DT={dt} POS={p8}{p4}{p2}{p1}={pos}'


status = http_get('status')
print(f"Connected to {hostname}, software version {status['software']}")

positions = http_get('aguwheel/config')['aguwheel']['positions']

print(f'\nVerifying {positions} positions of AGU wheel')

position = http_get(f'aguwheel/position')['aguwheel']['position']
if position == 808:
    print('ERROR: something else is already moving the wheel!')
    sys.exit()
if position == -1:
    print('  Starting at unknown position')
elif position >= 1024:
    print(f'  [X] Read bad position value: {decode_position_error_value(position)}')
    position = position & 0x0F
    if position == 0x0F:
        position = 0
else:
    print(f'  Starting in position {position}')

errorcount = 0

for i in range(positions):
    position = (position + 1) % positions
    print(f'  Moving to position {position}  ', end='\r', flush=True)
    status = http_put(f'aguwheel/position', {'aguwheel': {'position': position}})['aguwheel']['position']
    while status == 808:
        time.sleep(1)
        status = http_get(f'aguwheel/position')['aguwheel']['position']
    if status != position:
        if status == -1:
            print('\n  [X] Stopped in unknown position')
        elif status >= 0 and status < positions:
            print(f'\n  [X] Stopped at position {status}')
        else:
            print(f'\n  [X] Read bad position value: {decode_position_error_value(position)}')
        errorcount += 1

for i in range(positions):
    position -= 1
    if position < 0:
        position = positions - 1
    print(f'  Moving to position {position}  ', end='\r', flush=True)
    status = http_put(f'aguwheel/position', {'aguwheel': {'position': position}})['aguwheel']['position']
    while status == 808:
        time.sleep(1)
        status = http_get(f'aguwheel/position')['aguwheel']['position']
    if status != position:
        if status == -1:
            print('\n  [X] Stopped in unknown position')
        elif status >= 0 and status < positions:
            print(f'\n  [X] Stopped at position {status}')
        else:
            print(f'\n  [X] Read bad position value: {decode_position_error_value(position)}')
        errorcount += 1

if errorcount == 0:
    print('  SUCCESS!!!                                        ')
else:
    print(f'  {errorcount} FAILURES DETECTED                              ')
    sys.exit()

position_errors = [[0] * positions for _ in range(positions)]
position_errors_total = 0
move = http_get(f'aguwheel/position')
del move['timestamp']
move_from = move['aguwheel']['position']
move_to = 0
at = 0
trial = 0
print(f'\nBeginning {trials} trials of random positioning')
while trials > 0:
    trial += 1
    move_to = (move_from + randint(1, positions - 1)) % positions
    move['aguwheel']['position'] = move_to
    print(f'  trial #{trial}: moving from {move_from} to {move_to}          ', end='\r', flush=True)
    position = http_put(f'aguwheel/position', move)['aguwheel']['position']
    while position == 808:
        time.sleep(1)
        position = http_get(f'aguwheel/position')['aguwheel']['position']
    at = position
    if at != move_to:
        if at == -1:
            print(f'\n  [X] wheel stopped in unknown position moving to position {move_to}')
        elif at >= 0 and at < positions:
            print(f'\n  [X] wheel stopped at position {at} moving to position {move_to}')
        else:
            print(f'\n  [X] wheel reading bad position value: {decode_position_error_value(at)}')
        if move_from >= 0 and move_from < positions:
            position_errors[move_from][move_to] += 1
        position_errors_total += 1
        if at >= -1 and at < positions:
            move_from = at
        else:
            move_from = at & 0x0F
            if move_from == 0x0F:
                move_from= 0
    else:
        move_from = at
    trials -= 1

print(f'\n\nAGU wheel')
print('  Positioning errors:')
print(f'{" " * (8 + positions * 5 // 2)}To')
print(f'        {" ".join(f"{n:4}" for n in range(positions))}')
for i in range(positions):
    if i == positions // 2:
        print(f'  From {i:2}', end='')
    else:
        print(f'       {i:2}', end='')
    for j in range(positions):
        if j == i:
            print('    X', end='')
        else:
            print(f' {position_errors[i][j]:4}', end='')
    print('')
print(f'{" " * (3 + positions * 5 // 2)}Total: {position_errors_total:4}')
