import json
import random
import requests
import sys
import time

POLE_LENGTH_MM = 9.0

args = len(sys.argv)
if args < 2 or args > 3:
    print(f'usage: {sys.argv[0]} <hostname> [<trials>]\n  where trials = 1 - 9999 (default 10)')
    sys.exit()

hostname = sys.argv[1]

if args == 3:
    trials = int(sys.argv[2])
    if trials < 1 or trials > 9999:
        print('<trials> must be in the range 1 - 9999');
        sys.exit()
else:
    trials = 10

def http_get(url):
    response = requests.get(f'http://{hostname}/{url}')
    if response.status_code != 200:
        print(f'ERROR: received HTTP error {response.status_code}')
        sys.exit()
    return json.loads(response.text)

def http_put(url, body):
    response = requests.put(f'http://{hostname}/{url}', json=body)
    if response.status_code == 409:
        print(f"ERROR: {json.loads(response.text)['errmsg']}")
        sys.exit()
    if response.status_code != 200:
        print(f'ERROR: received HTTP error {response.status_code}')
        sys.exit()
    return json.loads(response.text)

def get_encoder_values(self):
    positions = [0, 0, 0]
    m2 = json.loads(requests.get(self._baseURL + 'm2/status').text)['m2']
    m2 = http_get('m2/status')['m2']
    positions[0] = m2['pole']['position']
    positions[1] = m2['pole_left']['position']
    positions[2] = m2['pole_right']['position']
    return positions

def get_target_positions(target_focus):
    positions = [0, 0, 0]
    positions[0] = positions[1] = positions[2] = int(target_focus * 256 / 0.003969)
    return positions

status = http_get('status')
print(f"Connected to {hostname}, software version {status['software']}")

print('Homing axes...', end='', flush=True)
http_put('m2/homed', {'m2': {'homed': True}})['m2']['homed']
homing = http_get('m2/moving')['m2']['moving']
while homing:
    time.sleep(1.0)
    homing = http_get('m2/moving')['m2']['moving']
print("complete.")

# move to the negative limit
print('moving to negative limit...')
http_put('m2/focus', {'m2': {'focus': -POLE_LENGTH_MM}})
moving = True
while moving:
    time.sleep(1.0)
    moving = http_get('m2/moving')['m2']['moving']
negative_limit = http_get('m2/focus')['m2']['focus']

# move to the postive limit
print('moving to positive limit...')
http_put('m2/focus', {'m2': {'focus': POLE_LENGTH_MM}})
moving = True
while moving:
    time.sleep(1.0)
    moving = http_get('m2/moving')['m2']['moving']
positive_limit = http_get('m2/focus')['m2']['focus']

print('Focus axis limits are %.3f to %.3f\n' % (positive_limit, negative_limit))

print(' commanded,   target 1,   target 2,   target 3', end='')
print(',       best,      delta', end='')
print(',    motor 1,    motor 2,    motor 3', end='')
print(',     actual,      delta,   reported,      delta')

while trials > 0:
    focus = round(random.uniform(negative_limit, positive_limit), 3)

    http_put('m2/focus', {'m2': {'focus': focus}})
    moving = True
    while moving:
        time.sleep(1.0)
        moving = http_get('m2/moving')['m2']['moving']
    reported_focus = float(http_get('m2/focus')['m2']['focus'])

    position = get_encoder_values()
    target = get_target_positions(focus)
    best_focus = (target[0] + target[1] + target[2]) / 3.0 / 256 * 0.003969
    best_delta = best_focus - focus
    actual_focus = (position[0] + position[1] + position[2]) / 3.0 / 256 * 0.003969
    actual_delta = actual_focus - focus
    reported_delta = reported_focus - focus
    print(
        '%10.3f, %10d, %10d, %10d, %10.3f, %10.3f, %10d, %10d, %10d, %10.3f, %10.3f, %10.3f, %10.3f'
        % (
            focus, target[0], target[1], target[2], best_focus, best_delta,
            position[0], position[1], position[2], actual_focus, actual_delta, reported_focus, reported_delta
        )
    )
    trials = trials - 1
    time.sleep(1.0)

