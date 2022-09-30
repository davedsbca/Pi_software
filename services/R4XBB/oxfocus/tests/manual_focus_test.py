import sys
import json
import requests
import time

FOCUS_STAGE_LENGTH_MM = 50.0
trials = 100

args = len(sys.argv)
if args < 2 or args > 3:
    print(f'usage: manual_focus_test <hostname> [<trials>] where trials = 1 - 999 (default {trials})')
    sys.exit()

hostname = sys.argv[1]
if args == 3:
    trials = int(sys.argv[2])
    if trials < 1 or trials > 999:
        print('<trials> must in in range 1 - 999')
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

print(f'Beginning {trials} trials of limit position reporting')
trial = 0
while trials > 0:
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
    trials -= 1

http_put('focus/position', {'focus': {'position': 0.0}})
moving = True
while moving:
    time.sleep(1.0)
    moving = http_get('focus/moving')['focus']['moving']
print(f'{trial} trials of limit position reporting complete.')
print(f'(avg/min/max) positive limit: {psum/trial:.3f}/{pmin:.3f}/{pmax:.3f} negative limit: {nsum/trial:.3f}/{nmin:.3f}/{nmax:.3f}')

