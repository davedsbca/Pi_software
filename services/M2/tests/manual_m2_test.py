import sys
import json
import random
import requests
import time

POLE_LENGTH_MM = 9.0
ERROR_THRESHOLD = 0.2
limit_trials = positioning_trials = 100

args = len(sys.argv)
if args != 2 and args != 4:
    print(f'usage: manual_m2_test <hostname> [<# limit trials> <# position trials>] where # trials = 1 - 999 (default {limit_trials})')
    sys.exit()

hostname = sys.argv[1]
if args == 4:
    limit_trials = int(sys.argv[2])
    positioning_trials = int(sys.argv[3])
    if limit_trials < 1 or limit_trials > 999:
        print('<# limit trials> must in in range 1 - 999')
        sys.exit()
    if positioning_trials < 1 or positioning_trials > 999:
        print('<# positioning trials> must in in range 1 - 999')
        sys.exit()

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

def report(msg: str) -> None:
    print(f'{msg:<67}', end='\r', flush=True)

status = http_get('status')
print(f"Connected to {hostname}, software version {status['software']}")

software_limits = http_get('m2/config')['m2']['software_limits']

nsum = 0
nmin = POLE_LENGTH_MM / 2
nmax = -POLE_LENGTH_MM / 2
psum = 0
pmin = POLE_LENGTH_MM / 2
pmax = -POLE_LENGTH_MM / 2

print(f'Beginning {limit_trials} trials of limit position reporting')
trial = 0
while limit_trials > 0:
    trial += 1

    # home the M2 stage
    report(f'  trial #{trial}: moving to home position...')
    http_put('m2/homed', {'m2': {'homed': True}})['m2']['homed']
    homing = http_get('m2/moving')['m2']['moving']
    while homing:
        time.sleep(1.0)
        homing = http_get('m2/moving')['m2']['moving']
    
    # move to the negative limit
    report(f'  trial #{trial}: moving to negative limit...')
    http_put('m2/focus', {'m2': {'focus': -POLE_LENGTH_MM / 2, 'ignore_software_limits': True}})
    moving = True
    while moving:
        time.sleep(1.0)
        moving = http_get('m2/moving')['m2']['moving']
    nlimit = http_get('m2/focus')['m2']['focus']
    nsum += nlimit
    if nlimit < nmin:
        nmin = nlimit
    if nlimit > nmax:
        nmax = nlimit
    
    # move to the postive limit
    report(f'  trial #{trial}: moving to positive limit...')
    http_put('m2/focus', {'m2': {'focus': POLE_LENGTH_MM / 2, 'ignore_software_limits': True}})
    moving = True
    while moving:
        time.sleep(1.0)
        moving = http_get('m2/moving')['m2']['moving']
    plimit = http_get('m2/focus')['m2']['focus']
    psum += plimit
    if plimit < pmin:
        pmin = plimit
    if plimit > pmax:
        pmax = plimit
    
    report(f'  trial #{trial}: positive limit: {plimit:.3f} negative limit: {nlimit:.3f}')
    print('')
    limit_trials -= 1

http_put('m2/focus', {'m2': {'focus': 0.0}})
moving = True
while moving:
    time.sleep(1.0)
    moving = http_get('m2/moving')['m2']['moving']
print(f'{trial} trials of limit position reporting complete.')
print(f'(avg/min/max) positive limit: {psum/trial:.3f}/{pmin:.3f}/{pmax:.3f} negative limit: {nsum/trial:.3f}/{nmin:.3f}/{nmax:.3f}')


print('')
print(f'Beginning {positioning_trials} trials of random positioning\n')
print('old (mm)    requested   new (mm)    Threshold   Delta       Errors')
print('position    position    position    (mm)        (mm)        (count)')
plimit = software_limits['positive_limit']
nlimit = software_limits['negative_limit']
errors = 0
oldpos = http_get('m2/focus')['m2']['focus']
trial = 0
while positioning_trials > 0:
    trial += 1

    # move to a random position
    reqpos = round(random.uniform(nlimit, plimit), 3)
    report(f'  trial #{trial}: moving to {reqpos:.3f}...')
    http_put('m2/focus', {'m2': {'focus': reqpos}})
    moving = True
    while moving:
        time.sleep(1.0)
        moving = http_get('m2/moving')['m2']['moving']
    newpos = http_get('m2/focus')['m2']['focus']
    delta = reqpos - newpos
    if abs(delta) > ERROR_THRESHOLD:
        errors += 1
    report(f'{oldpos:<12.3f}{reqpos:<12.3f}{newpos:<12.3f}{ERROR_THRESHOLD:<12.3f}{delta:<12.3f}{errors:<12d}')
    print('')
    oldpos = newpos
    positioning_trials -= 1

print(f'{trial} trials of random positioning complete.')
