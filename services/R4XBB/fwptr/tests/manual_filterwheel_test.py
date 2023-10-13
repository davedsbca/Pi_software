import sys
import json
import requests
import time
from random import randint

trials = 1000

args = len(sys.argv)
if args < 2 or args > 3:
    print(f'usage: manual_motion_test <hostname> [<trials>]\n  where trials = 1 - 9999 (default {trials})')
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
        print('ERROR: something else is already moving the filterwheel!')
        sys.exit()
    if response.status_code != 200:
        print(f'ERROR: Received HTTP error {response.status_code}')
        sys.exit()
    return json.loads(response.text)


def decode_position_error_value(value):
    dt = 'H' if value & 64 else 'L'
    ev = 'L' if value & 32 else 'H'
    od = 'L' if value & 16 else 'H'
    p8 = 'L' if value & 8 else 'H'
    p4 = 'L' if value & 4 else 'H'
    p2 = 'L' if value & 2 else 'H'
    p1 = 'L' if value & 1 else 'H'
    pos = value & 0x0F
    if pos == 0x0F:
        pos = 0
    return f'DT={dt} EV={ev} OD={od} POS={p8}{p4}{p2}{p1}={pos}'


status = http_get('status')
print(f"Connected to {hostname}, software version {status['software']}")

positions = []
wheels = http_get('filterwheels/type')
for wheel in wheels['filterwheels']:
    positions.append(wheel['filterwheel']['type']['positions'])
wheels = len(wheels['filterwheels'])

for i in range(wheels):
    print(f'\nVerifying {positions[i]} positions of filter wheel {i}')

    position = http_get(f'filterwheel/{i}/position')['filterwheel']['position']
    if position == 808:
        print('ERROR: something else is already moving the filterwheel!')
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

    for j in range(positions[i]):
        position = (position + 1) % positions[i]
        print(f'  Moving to position {position}  ', end='\r', flush=True)
        status = http_put(f'filterwheel/{i}/position', {'filterwheel': {'id': i, 'position': position}})
        status = status['filterwheel']['position']
        while status == 808:
            time.sleep(1)
            status = http_get(f'filterwheel/{i}/position')['filterwheel']['position']
        if status != position:
            if status == -1:
                print('\n  [X] Stopped in unknown position')
            elif status >= 0 and status < positions[i]:
                print(f'\n  [X] Stopped at position {status}')
            else:
                print(f'\n  [X] Read bad position value: {decode_position_error_value(position)}')
            errorcount += 1

    for j in range(positions[i]):
        position -= 1
        if position < 0:
            position = positions[i] - 1
        print(f'  Moving to position {position}  ', end='\r', flush=True)
        status = http_put(f'filterwheel/{i}/position', {'filterwheel': {'id': i, 'position': position, 'shortest_path': True}})
        status = status['filterwheel']['position']
        while status == 808:
            time.sleep(1)
            status = http_get(f'filterwheel/{i}/position')['filterwheel']['position']
        if status != position:
            if status == -1:
                print('\n  [X] Stopped in unknown position')
            elif status >= 0 and status < positions[i]:
                print(f'\n  [X] Stopped at position {status}')
            else:
                print(f'\n  [X] Read bad position value: {decode_position_error_value(position)}')
            errorcount += 1

    if errorcount == 0:
        print('  SUCCESS!!!                                        ')
    else:
        print(f'  {errorcount} FAILURES DETECTED                              ')
        sys.exit()

position_errors = [[[0] * max(positions) for _ in range(max(positions))] for _ in range(wheels)]
position_errors_total = [0] * wheels
move_from = []
move = http_get('filterwheels/position')
del move['timestamp']
for position in move['filterwheels']:
    move_from.append(position['filterwheel']['position'])
    position['filterwheel']['shortest_path'] = True
move_to = [0] * wheels
at = [0] * wheels
trial = 0
print(f'\nBeginning {trials} trials of random positioning')
while trials > 0:
    trial += 1
    for i in range(wheels):
        move_to[i] = (move_from[i] + randint(1, positions[i] - 1)) % positions[i]
        move['filterwheels'][i]['filterwheel']['position'] = move_to[i]
    print(f'  trial #{trial}: moving from {move_from} to {move_to}          ', end='\r', flush=True)
    position = http_put('filterwheels/position', move)['filterwheels']
    for i in range(wheels):
        status = position[i]['filterwheel']['position']
        if status == 808:
            break
    while status == 808:
        time.sleep(1)
        position = http_get('filterwheels/position')['filterwheels']
        for i in range(wheels):
            status = position[i]['filterwheel']['position']
            if status == 808:
                break
    for i in range(wheels):
        at[i] = position[i]['filterwheel']['position']
        if at[i] != move_to[i]:
            if at[i] == -1:
                print(f'\n  [X] filterwheel {i} stopped in unknown position moving to position {move_to[i]}')
            elif at[i] >= 0 and at[i] < positions[i]:
                print(f'\n  [X] filterwheel {i} stopped at position {at[i]} moving to position {move_to[i]}')
            else:
                print(f'\n  [X] filterwheel {i} reading bad position value: {decode_position_error_value(at[i])}')
            if move_from[i] >= 0 and move_from[i] < positions[i]:
                position_errors[i][move_from[i]][move_to[i]] += 1
            position_errors_total[i] += 1
            if at[i] >= -1 and at[i] < positions[i]:
                move_from[i] = at[i]
            else:
                move_from[i] = at[i] & 0x0F
                if move_from[i] == 0x0F:
                    move_from[i] = 0
        else:
            move_from[i] = at[i]
    trials -= 1

print(' ')
for i in range(wheels):
    print(f'\nFilter wheel {i}')
    print('  Positioning errors:')
    print(f'{" " * (8 + positions[i] * 5 // 2)}To')
    print(f'        {" ".join(f"{n:4}" for n in range(positions[i]))}')
    for j in range(positions[i]):
        if j == positions[i] // 2:
            print(f'  From {j:2}', end='')
        else:
            print(f'       {j:2}', end='')
        for k in range(positions[i]):
            if k == j:
                print('    X', end='')
            else:
                print(f' {position_errors[i][j][k]:4}', end='')
        print('')
    print(f'{" " * (3 + positions[i] * 5 // 2)}Total: {position_errors_total[i]:4}')
