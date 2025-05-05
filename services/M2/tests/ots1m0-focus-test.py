import json
import random
import requests
import sys
import time

POLE_MM_PER_STEP = 0.003969   # linear motion per full motor step
POLE_LENGTH_MM = 9.0
POLE_MOTOR_MICROSTEPPING = 256
POLE_USTEPS_PER_MM = POLE_MOTOR_MICROSTEPPING / POLE_MM_PER_STEP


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
    response_text = json.loads(response.text)
    if response.status_code != 200:
        if 'errmsg' in response_text:
            print(f"ERROR: {response_text['errmsg']}")
        else:
            print(f'ERROR: received HTTP error {response.status_code}            ')
        sys.exit()
    return response_text

def http_put(url, body):
    response = requests.put(f'http://{hostname}/{url}', json=body)
    response_text = json.loads(response.text)
    if response.status_code != 200:
        if 'errmsg' in response_text:
            print(f"ERROR: {response_text['errmsg']}")
        else:
            print(f'ERROR: received HTTP error {response.status_code}            ')
        sys.exit()
    return response_text

def get_encoder_values():
    positions = [0, 0, 0]
    m2 = http_get('m2/status')['m2']
    positions[0] = round(m2['pole']['position'] * POLE_USTEPS_PER_MM)
    positions[1] = round(m2['pole_left']['position'] * POLE_USTEPS_PER_MM)
    positions[2] = round(m2['pole_right']['position'] * POLE_USTEPS_PER_MM)
    return positions

def get_target_positions(target_focus):
    position = round(target_focus * POLE_USTEPS_PER_MM)
    return [position, position, position]

status = http_get('status')
print(f"Connected to {hostname}, software version {status['software']}")

software_limits = http_get('m2/config')['m2']['software_limits']

print('Homing axes...', end='', flush=True)
http_put('m2/homed', {'m2': {'homed': True}})
homing = http_get('m2/moving')['m2']['moving']
while homing:
    time.sleep(1.0)
    homing = http_get('m2/moving')['m2']['moving']
print("complete.")

# move to the negative limit
print('moving to negative limit...')
http_put('m2/focus', {'m2': {'focus': -POLE_LENGTH_MM / 2, 'ignore_software_limits': True}})
moving = True
while moving:
    time.sleep(1.0)
    moving = http_get('m2/moving')['m2']['moving']
negative_limit = http_get('m2/focus')['m2']['focus']

# move to the postive limit
print('moving to positive limit...')
http_put('m2/focus', {'m2': {'focus': POLE_LENGTH_MM / 2, 'ignore_software_limits': True}})
moving = True
while moving:
    time.sleep(1.0)
    moving = http_get('m2/moving')['m2']['moving']
positive_limit = http_get('m2/focus')['m2']['focus']

print(f'Focus axis hardware limits are {positive_limit:.3f} to {negative_limit:.3f}\n')

print(
    ' commanded,   target 1,   target 2,   target 3'
    ',       best,      delta'
    ',    motor 1,    motor 2,    motor 3'
    ',     actual,      delta,   reported,      delta'
)

negative_limit = software_limits['negative_limit']
positive_limit = software_limits['positive_limit']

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
    best_focus = (target[0] + target[1] + target[2]) / (3.0 * POLE_USTEPS_PER_MM)
    best_delta = best_focus - focus
    actual_focus = (position[0] + position[1] + position[2]) / (3.0 * POLE_USTEPS_PER_MM)
    actual_delta = actual_focus - best_focus
    reported_delta = reported_focus - best_focus
    print(
        f'{focus:10.3f}, {target[0]:10d}, {target[1]:10d}, {target[2]:10d}, {best_focus:10.3f}, {best_delta:10.3f}'
        f', {position[0]:10d}, {position[1]:10d}, {position[2]:10d}, {actual_focus:10.3f}, {actual_delta:10.3f}'
        f', {reported_focus:10.3f}, {reported_delta:10.3f}'
    )
    trials = trials - 1
    time.sleep(1.0)

