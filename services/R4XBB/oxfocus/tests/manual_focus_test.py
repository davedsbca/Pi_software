import sys
import json
import random
import requests
import time

FOCUS_STAGE_LENGTH_MM = 50.0
ERROR_THRESHOLD = 0.2
limit_trials = positioning_trials = 100

args = len(sys.argv)
if args != 2 and args != 4:
    print(f'usage: manual_focus_test <hostname> [<# limit trials> <# position trials>] where # trials = 1 - 999 (default {limit_trials})')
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

def report(msg: str) -> None:
    print(f'{msg:<67}', end='\r', flush=True)

status = http_get('status')
print(f"Connected to {hostname}, software version {status['software']}")

nsum = 0
nmin = FOCUS_STAGE_LENGTH_MM
nmax = -FOCUS_STAGE_LENGTH_MM
psum = 0
pmin = FOCUS_STAGE_LENGTH_MM
pmax = -FOCUS_STAGE_LENGTH_MM

print(f'Beginning {limit_trials} trials of limit position reporting')
trial = 0
while limit_trials > 0:
    trial += 1

    # home the focus stage
    report(f'  trial #{trial}: moving to home position...')
    homing = http_put('focus/homing', {'focus': {'homing': True}})['focus']['homing']
    while homing:
        time.sleep(1.0)
        homing = http_get('focus/homing')['focus']['homing']
    
    # move to the negative limit
    report(f'  trial #{trial}: moving to negative limit...')
    http_put('focus/position', {'focus': {'position': -FOCUS_STAGE_LENGTH_MM}})
    moving = True
    while moving:
        time.sleep(1.0)
        moving = http_get('focus/moving')['focus']['moving']
    nlimit = http_get('focus/position')['focus']['position']
    nsum += nlimit
    if nlimit < nmin:
        nmin = nlimit
    if nlimit > nmax:
        nmax = nlimit
    
    # move to the postive limit
    report(f'  trial #{trial}: moving to positive limit...')
    http_put('focus/position', {'focus': {'position': FOCUS_STAGE_LENGTH_MM}})
    moving = True
    while moving:
        time.sleep(1.0)
        moving = http_get('focus/moving')['focus']['moving']
    plimit = http_get('focus/position')['focus']['position']
    psum += plimit
    if plimit < pmin:
        pmin = plimit
    if plimit > pmax:
        pmax = plimit
    
    report(f'  trial #{trial}: positive limit: {plimit:.3f} negative limit: {nlimit:.3f}')
    print('')
    limit_trials -= 1

http_put('focus/position', {'focus': {'position': 0.0}})
moving = True
while moving:
    time.sleep(1.0)
    moving = http_get('focus/moving')['focus']['moving']
print(f'{trial} trials of limit position reporting complete.')
print(f'(avg/min/max) positive limit: {psum/trial:.3f}/{pmin:.3f}/{pmax:.3f} negative limit: {nsum/trial:.3f}/{nmin:.3f}/{nmax:.3f}')


print('')
print(f'Beginning {positioning_trials} trials of random positioning\n')
print('old (mm)    requested   new (mm)    Threshold   Delta       Errors')
print('position    position    position    (mm)        (mm)        (count)')
plimit = round(psum / trial, 3) - 0.5
nlimit = round(nsum / trial, 3) + 0.5
errors = 0
oldpos = http_get('focus/position')['focus']['position']
trial = 0
while positioning_trials > 0:
    trial += 1

    # move to a random position
    reqpos = round(random.uniform(nlimit, plimit), 3)
    report(f'  trial #{trial}: moving to {reqpos:.3f}...')
    http_put('focus/position', {'focus': {'position': reqpos}})
    moving = True
    while moving:
        time.sleep(1.0)
        moving = http_get('focus/moving')['focus']['moving']
    newpos = http_get('focus/position')['focus']['position']
    delta = reqpos - newpos
    if abs(delta) > ERROR_THRESHOLD:
        errors += 1
    report(f'{oldpos:<12.3f}{reqpos:<12.3f}{newpos:<12.3f}{ERROR_THRESHOLD:<12.3f}{delta:<12.3f}{errors:<12d}')
    print('')
    oldpos = newpos
    positioning_trials -= 1

print(f'{trial} trials of random positioning complete.')
