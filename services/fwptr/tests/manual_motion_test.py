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

host = sys.argv[1]
if args == 3:
    trials = int(sys.argv[2])
    if trials < 1 or trials > 9999:
        print('<trials> must be in range 1 - 9999')
        sys.exit()


def http_get(url):
    response = requests.get(f'http://{host}/{url}')
    if response.status_code != 200:
        print(f'ERROR: Received HTTP error {response.status_code}')
        sys.exit()
    return json.loads(response.text)


def http_put(url, body):
    response = requests.put(f'http://{host}/{url}', json=body)
    if response.status_code == 409:
        print('ERROR: something else is already moving the filterwheel!')
        sys.exit()
    if response.status_code != 200:
        print(f'ERROR: Received HTTP error {response.status_code}')
        sys.exit()
    return json.loads(response.text)


status = http_get('status')
print(f"Connected to {host}, software version {status['software']}")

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
            print('  [X] Stopped ', end='')
            if status == -1:
                print('in unknown position')
            else:
                print(f'at position {status}')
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
            position_errors[i][move_from[i]][move_to[i]] += 1
            position_errors_total[i] += 1
    if at != move_to:
        print(f'  [X] Positioning error: moved from {move_from} to {at} not {move_to}')
    move_from = at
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
