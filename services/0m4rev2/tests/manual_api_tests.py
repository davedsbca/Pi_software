import json
import requests
import sys
import time

FILTERWHEEL_MOTION_TIMEOUT_SECS = 10.0
FAN_SETTINGS_TIMEOUT_SECS = 10.0

if len(sys.argv) != 2:
    print(f'usage: {sys.argv[0]}, <host>\n  where host = API server hostname or IP address')
    sys.exit()

host = sys.argv[1]
baseURL = f'http://{host}/'

print('''
0m4 Pi Controller Web API Test

The purpose of this test is to verify the proper behavior of all web API endpoints
This test presumes there are exactly two mechanically sound filter wheels and three
four pin fans properly configured and connected to the Pi controller board.

''')

filterwheel_positions = [0, 0]
fan_pins = [0, 0, 0]
fan_vdcs = [0.0, 0.0, 0.0]
fan_speedctrls = ['none', 'none', 'none']
fan_rpms = [0, 0, 0]

print('testing Get All Filterwheels...', end='', flush=True)
requestURL = f'{baseURL}filterwheels'
response = requests.get(requestURL)
status_code = response.status_code
assert(status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
assert(filterwheel_count == 2), f'Found {filterwheel_count} filterwheel(s), expected 2'
for i in range(filterwheel_count):
    filterwheel = filterwheel_list[i]['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_positions[i] = filterwheel['type']['positions']
    assert(filterwheel_positions[i] in [9, 11, 14]),\
        f'Found "positions": {filterwheel_positions[i]}, expected 9, 11 or 14'
    filterwheel_homing = filterwheel['homing']
    assert not filterwheel_homing, f'Found "homing": true, expected false'
    filterwheel_position = filterwheel['position']
    assert(-1 <= filterwheel_position < filterwheel_positions[i]),\
        f'found "position": {filterwheel_position}, expected -1 - {filterwheel_positions[i] - 1}'
    filterwheel_temperature = filterwheel['environment']['temperature']
    assert(-46.85 <= filterwheel_temperature <= 128.87),\
        f'Found "temperature": {filterwheel_temperature}, expected -48.85 - 128.87'
    filterwheel_humidity = filterwheel['environment']['humidity']
    assert (-6.0 <= filterwheel_humidity <= 119.0), f'Found "humidity": {filterwheel_humidity}, expected -6.0 - 119.0'
print('passed')

print('testing Get All Filterwheel Types...', end='', flush=True)
requestURL = f'{baseURL}filterwheels/type'
response = requests.get(requestURL)
status_code = response.status_code
assert(status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
assert(filterwheel_count == 2), f'Found {filterwheel_count} filterwheel(s), expected 2'
for i in range(filterwheel_count):
    filterwheel = filterwheel_list[i]['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_positions[i] = filterwheel['type']['positions']
    assert(filterwheel_positions[i] in [9, 11, 14]),\
        f'Found "positions": {filterwheel_positions[i]}, expected 9, 11 or 14'
print('passed')

print('testing Get All Filterwheels Homing Status...', end='', flush=True)
requestURL = f'{baseURL}filterwheels/homing'
response = requests.get(requestURL)
status_code = response.status_code
assert(status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
assert(filterwheel_count == 2), f'Found {filterwheel_count} filterwheel(s), expected 2'
for i in range(filterwheel_count):
    filterwheel = filterwheel_list[i]['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_homing = filterwheel['homing']
    assert not filterwheel_homing, f'Found "homing": true, expected false'
print('passed')

print('testing Home All Filterwheels...', end='', flush=True)
filterwheel_homing = False
requestURL = f'{baseURL}filterwheels/homing'
requestBody = {
    'filterwheels': [
        {
            'filterwheel': {
                'id': 0,
                'homing': True
            }
        },
        {
            'filterwheel': {
                'id': 1,
                'homing': True
            }
        }
    ]
}
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
assert(filterwheel_count == 2), f'Found {filterwheel_count} filterwheel(s), expected 2'
for i in range(filterwheel_count):
    filterwheel = filterwheel_list[i]['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_homing = filterwheel['homing']
    assert filterwheel_homing, f'Found "homing": false, expected true'
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 409), f'PUT {requestURL} returned {status_code}, expected 409'
response = json.loads(response.text)
timestamp = response['timestamp']
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
assert(filterwheel_count == 2), f'Found {filterwheel_count} filterwheel(s), expected 2'
for i in range(filterwheel_count):
    filterwheel = filterwheel_list[i]['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_homing = filterwheel['homing']
    assert filterwheel_homing, f'Found "homing": false, expected true'
start = time.perf_counter()
while filterwheel_homing:
    assert(time.perf_counter() - start < FILTERWHEEL_MOTION_TIMEOUT_SECS), 'timeout homing filterwheels'
    time.sleep(1)
    response = json.loads(requests.get(requestURL).text)
    filterwheel_list = response['filterwheels']
    filterwheel_count = len(filterwheel_list)
    filterwheel_homing = False
    for i in range(filterwheel_count):
        if filterwheel_list[i]['filterwheel']['homing']:
            filterwheel_homing = True
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
for i in range(filterwheel_count):
    filterwheel_homing = filterwheel_list[i]['filterwheel']['homing']
    assert filterwheel_homing, f'Found "homing": false, expected true'
requestBody['filterwheels'][0]['filterwheel']['homing'] = False
requestBody['filterwheels'][1]['filterwheel']['homing'] = False
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
time.sleep(0.25)
response = json.loads(requests.get(requestURL).text)
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
for i in range(filterwheel_count):
    assert not filterwheel_list[i]['filterwheel']['homing'], f'Found "homing": true, expected false'
requestBody['filterwheels'][0]['filterwheel']['homing'] = True
requestBody['filterwheels'][1]['filterwheel']['homing'] = True
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
filterwheel_homing = True
while filterwheel_homing:
    assert(time.perf_counter() - start < FILTERWHEEL_MOTION_TIMEOUT_SECS), 'timeout homing filterwheels'
    time.sleep(1)
    response = json.loads(requests.get(requestURL).text)
    filterwheel_list = response['filterwheels']
    filterwheel_count = len(filterwheel_list)
    filterwheel_homing = False
    for i in range(filterwheel_count):
        if filterwheel_list[i]['filterwheel']['homing']:
            filterwheel_homing = True
print('passed')

print('testing Get All Filterwheel Positions...', end='', flush=True)
requestURL = f'{baseURL}filterwheels/position'
response = requests.get(requestURL)
status_code = response.status_code
assert(status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
assert(filterwheel_count == 2), f'Found {filterwheel_count} filterwheel(s), expected 2'
for i in range(filterwheel_count):
    filterwheel = filterwheel_list[i]['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_position = filterwheel['position']
    assert(filterwheel_position == 0), f'found "position": {filterwheel_position}, expected 0'
print('passed')

print('testing Set All Filterwheel Positions...', end='', flush=True)
filterwheel_position = -1
requestURL = f'{baseURL}filterwheels/position'
requestBody = {
    'filterwheels': [
        {
            'filterwheel': {
                'id': 0,
                'position': 6
            }
        },
        {
            'filterwheel': {
                'id': 1,
                'position': 7
            }
        }
    ]
}
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
assert(filterwheel_count == 2), f'Found {filterwheel_count} filterwheel(s), expected 2'
for i in range(filterwheel_count):
    filterwheel = filterwheel_list[i]['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_position = filterwheel['position']
    assert(filterwheel_position == 808), f'Found "position": {filterwheel_position}, expected 808'
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 409), f'PUT {requestURL} returned {status_code}, expected 409'
response = json.loads(response.text)
timestamp = response['timestamp']
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
assert(filterwheel_count == 2), f'Found {filterwheel_count} filterwheel(s), expected 2'
for i in range(filterwheel_count):
    filterwheel = filterwheel_list[i]['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_position = filterwheel['position']
    assert(filterwheel_position == 808), f'Found "position": {filterwheel_position}, expected 808'
start = time.perf_counter()
while filterwheel_position == 808:
    assert(time.perf_counter() - start < FILTERWHEEL_MOTION_TIMEOUT_SECS), 'timeout positioning filterwheels'
    time.sleep(1)
    response = json.loads(requests.get(requestURL).text)
    filterwheel_list = response['filterwheels']
    filterwheel_count = len(filterwheel_list)
    filterwheel_position = -1
    for i in range(filterwheel_count):
        if filterwheel_list[i]['filterwheel']['position'] == 808:
            filterwheel_position = 808
requestBody['filterwheels'][0]['filterwheel']['position'] = 0
requestBody['filterwheels'][1]['filterwheel']['position'] = 0
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
for i in range(filterwheel_count):
    filterwheel_position = filterwheel_list[i]['filterwheel']['position']
    assert filterwheel_position == 808, f'Found "position": {filterwheel_position}, expected 808'
requestBody['filterwheels'][0]['filterwheel']['position'] = -1
requestBody['filterwheels'][1]['filterwheel']['position'] = -1
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
time.sleep(0.25)
response = json.loads(requests.get(requestURL).text)
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
for i in range(filterwheel_count):
    assert(filterwheel_list[i]['filterwheel']['position'] != 808), f'Found "position": 808, expected -1'
print('passed')

print('testing Get All Filterwheel Environments...', end='', flush=True)
requestURL = f'{baseURL}filterwheels/environment'
response = requests.get(requestURL)
status_code = response.status_code
assert(status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
filterwheel_list = response['filterwheels']
filterwheel_count = len(filterwheel_list)
assert(filterwheel_count == 2), f'Found {filterwheel_count} filterwheel(s), expected 2'
for i in range(filterwheel_count):
    filterwheel = filterwheel_list[i]['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_temperature = filterwheel['environment']['temperature']
    assert(-46.85 <= filterwheel_temperature <= 128.87),\
        f'Found "temperature": {filterwheel_temperature}, expected -48.85 - 128.87'
    filterwheel_humidity = filterwheel['environment']['humidity']
    assert (-6.0 <= filterwheel_humidity <= 119.0), f'Found "humidity": {filterwheel_humidity}, expected -6.0 - 119.0'
print('passed')

for i in range(filterwheel_count):

    print(f'testing Get Filterwheel {i}...', end='', flush=True)
    requestURL = f'{baseURL}filterwheel/{i}'
    response = requests.get(requestURL)
    status_code = response.status_code
    assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    filterwheel = response['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    positions = filterwheel['type']['positions']
    assert(positions == filterwheel_positions[i]),\
        f'Found "positions": {positions}, expected {filterwheel_positions[i]}'
    filterwheel_homing = filterwheel['homing']
    assert not filterwheel_homing, f'Found "homing": true, expected false'
    filterwheel_position = filterwheel['position']
    assert(-1 <= filterwheel_position < filterwheel_positions[i]),\
        f'found "position": {filterwheel_position}, expected -1 - {filterwheel_positions[i] - 1}'
    filterwheel_temperature = filterwheel['environment']['temperature']
    assert(-46.85 <= filterwheel_temperature <= 128.87),\
        f'Found "temperature": {filterwheel_temperature}, expected -48.85 - 128.87'
    filterwheel_humidity = filterwheel['environment']['humidity']
    assert (-6.0 <= filterwheel_humidity <= 119.0), f'Found "humidity": {filterwheel_humidity}, expected -6.0 - 119.0'
    print('passed')

    print(f'testing Get Filterwheel {i} Type...', end='', flush=True)
    requestURL = f'{baseURL}filterwheel/{i}/type'
    response = requests.get(requestURL)
    status_code = response.status_code
    assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    filterwheel = response['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    positions = filterwheel['type']['positions']
    assert(positions == filterwheel_positions[i]),\
        f'Found "positions": {positions}, expected {filterwheel_positions[i]}'
    print('passed')

    print('testing Get Filterwheel {i} Homing Status...', end='', flush=True)
    requestURL = f'{baseURL}filterwheel/{i}/homing'
    response = requests.get(requestURL)
    status_code = response.status_code
    assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    filterwheel = response['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_homing = filterwheel['homing']
    assert not filterwheel_homing, f'Found "homing": true, expected false'
    print('passed')

    print(f'testing Home Filterwheel {i}...')
    requestURL = f'{baseURL}filterwheel/{i}/homing'
    requestBody = {
        'filterwheel': {
            'id': i,
            'homing': True
        }
    }
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    filterwheel = response['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_homing = filterwheel['homing']
    assert filterwheel_homing, f'Found "homing": false, expected true'
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 409), f'PUT {requestURL} returned {status_code}, expected 409'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    filterwheel = response['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_homing = filterwheel['homing']
    assert filterwheel_homing, f'Found "homing": false, expected true'
    start = time.perf_counter()
    while filterwheel_homing:
        assert(time.perf_counter() - start < FILTERWHEEL_MOTION_TIMEOUT_SECS), f'timeout homing filterwheel {i}'
        time.sleep(1)
        response = json.loads(requests.get(requestURL).text)
        filterwheel_homing = response['filterwheel']['homing']
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    filterwheel_homing = response['filterwheel']['homing']
    assert filterwheel_homing, f'Found "homing": false, expected true'
    requestBody['filterwheel']['homing'] = False
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
    time.sleep(0.25)
    response = json.loads(requests.get(requestURL).text)
    filterwheel_homing = response['filterwheel']['homing']
    assert not filterwheel_homing, f'Found "homing": true, expected false'
    requestBody['filterwheel']['homing'] = True
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
    filterwheel_homing = True
    while filterwheel_homing:
        assert(time.perf_counter() - start < FILTERWHEEL_MOTION_TIMEOUT_SECS), f'timeout homing filterwheel {i}'
        time.sleep(1)
        response = json.loads(requests.get(requestURL).text)
        filterwheel_homing = response['filterwheel']['homing']
    print('passed')

    print(f'testing Get Filterwheel {i} Position...', end='', flush=True)
    requestURL = f'{baseURL}filterwheel/{i}/position'
    response = requests.get(requestURL)
    status_code = response.status_code
    assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    filterwheel = response['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_position = filterwheel['position']
    assert(-1 <= filterwheel_position < filterwheel_positions[i]),\
        f'found "position": {filterwheel_position}, expected -1 - {filterwheel_positions[i] - 1}'
    print('passed')

    print(f'testing Set Filterwheel {i} Position...')
    requestURL = f'{baseURL}filterwheel/{i}/position'
    requestBody = {
        'filterwheel': {
            'id': i,
            'position': 5
        }
    }
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    filterwheel = response['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_position = filterwheel['position']
    assert(filterwheel_position == 808), f'Found "position": {filterwheel_position}, expected 808'
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 409), f'PUT {requestURL} returned {status_code}, expected 409'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    filterwheel = response['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_position = filterwheel['position']
    assert(filterwheel_position == 808), f'Found "position": {filterwheel_position}, expected 808'
    start = time.perf_counter()
    while filterwheel_position == 808:
        assert(time.perf_counter() - start < FILTERWHEEL_MOTION_TIMEOUT_SECS), f'timeout positioning filterwheel {i}'
        time.sleep(1)
        response = json.loads(requests.get(requestURL).text)
        filterwheel_position = response['filterwheel']['position']
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    filterwheel_position = response['filterwheel']['position']
    assert(filterwheel_position == 808), f'Found "position": {filterwheel_position}, expected 808'
    requestBody['filterwheel']['position'] = -1
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
    time.sleep(0.25)
    response = json.loads(requests.get(requestURL).text)
    filterwheel_position = response['filterwheel']['position']
    assert(filterwheel_position != 808), f'Found "position": 808, expected -1'
    print('passed')

    print(f'testing Get Filterwheel {i} Environment...', end='', flush=True)
    requestURL = f'{baseURL}filterwheel/{i}/environment'
    response = requests.get(requestURL)
    status_code = response.status_code
    assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    filterwheel = response['filterwheel']
    filterwheel_id = filterwheel['id']
    assert(filterwheel_id == i), f'Found "id": {filterwheel_id}, expected {i}'
    filterwheel_temperature = filterwheel['environment']['temperature']
    assert(-46.85 <= filterwheel_temperature <= 128.87),\
        f'Found "temperature": {filterwheel_temperature}, expected -48.85 - 128.87'
    filterwheel_humidity = filterwheel['environment']['humidity']
    assert (-6.0 <= filterwheel_humidity <= 119.0), f'Found "humidity": {filterwheel_humidity}, expected -6.0 - 119.0'
    print('passed')

print('testing Get All Fans...', end='', flush=True)
requestURL = f'{baseURL}fans'
response = requests.get(requestURL)
status_code = response.status_code
assert(status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
fan_list = response['fans']
fan_count = len(fan_list)
assert(fan_count == 3), f'Found {fan_count} fan(s), expected 3'
for i in range(fan_count):
    fan = fan_list[i]['fan']
    fan_id = fan['id']
    assert(fan_id == i), f'Found "id": {fan_id}, expected {i}'
    fan_pins[i] = fan['type']['pins']
    assert(fan_pins[i] in [2, 3, 4]), f'Found "pins": {fan_pins[i]}, expected 2, 3 or 4'
    fan_vdcs[i] = fan['type']['vdc']
    assert(5.0 <= fan_vdcs[i] <= 20.0), f'Found "vdc": {fan_vdcs[i]}, expected 5.0 - 20.0'
    fan_speedctrls[i] = fan['type']['speed_ctrl']
    assert(fan_speedctrls[i] in ['none', 'reduce_vdc', 'pwm']),\
        f'Found "speed_ctrl": {fan_speedctrls[i]}, expected none, reduce_vdc or pwm'
    fan_enabled = fan['settings']['enabled']
    fan_speed = fan['settings']['speed_percent']
    assert(0 <= fan_speed <= 100), f'found "speed_percent": {fan_speed}, expected 10 - 100'
    fan_rpm = fan['rpm']
    assert (0 <= fan_rpm <= 8000), f'found "rpm": {fan_rpm}, expected 0 - 8000'
print('passed')

print('testing Get All Fan Types...', end='', flush=True)
requestURL = f'{baseURL}fans/type'
response = requests.get(requestURL)
status_code = response.status_code
assert(status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
fan_list = response['fans']
fan_count = len(fan_list)
assert(fan_count == 3), f'Found {fan_count} fan(s), expected 3'
for i in range(fan_count):
    fan = fan_list[i]['fan']
    fan_id = fan['id']
    assert(fan_id == i), f'Found "id": {fan_id}, expected {i}'
    pin_count = fan['type']['pins']
    assert(pin_count == fan_pins[i]), f'Found "pins": {pin_count}, expected {fan_pins[i]}'
    volts_dc = fan['type']['vdc']
    assert(volts_dc == fan_vdcs[i]), f'Found "vdc": {volts_dc}, expected {fan_vdcs[i]}'
    speed_ctrl = fan['type']['speed_ctrl']
    assert(speed_ctrl == fan_speedctrls[i]), f'Found "speed_ctrl": {speed_ctrl}, expected {fan_speedctrls[i]}'
print('passed')

print('testing Get All Fan Settings...', end='', flush=True)
requestURL = f'{baseURL}fans/settings'
response = requests.get(requestURL)
status_code = response.status_code
assert(status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
fan_list = response['fans']
fan_count = len(fan_list)
assert(fan_count == 3), f'Found {fan_count} fan(s), expected 3'
for i in range(fan_count):
    fan = fan_list[i]['fan']
    fan_id = fan['id']
    assert(fan_id == i), f'Found "id": {fan_id}, expected {i}'
    fan_enabled = fan['settings']['enabled']
    fan_speed = fan['settings']['speed_percent']
    assert(0 <= fan_speed <= 100), f'found "speed_percent": {fan_speed}, expected 10 - 100'
print('passed')

print('testing Get All Fan RPMs...', end='', flush=True)
requestURL = f'{baseURL}fans/rpm'
response = requests.get(requestURL)
status_code = response.status_code
assert(status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
fan_list = response['fans']
fan_count = len(fan_list)
assert(fan_count == 3), f'Found {fan_count} fan(s), expected 3'
for i in range(fan_count):
    fan = fan_list[i]['fan']
    fan_id = fan['id']
    assert(fan_id == i), f'Found "id": {fan_id}, expected {i}'
    fan_rpm = fan['rpm']
    assert (0 <= fan_rpm <= 8000), f'found "rpm": {fan_rpm}, expected 0 - 8000'
print('passed')

print('testing Set All Fan Settings...', end='', flush=True)
requestURL = f'{baseURL}fans/settings'
requestBody = {
    'fans': [
        {
            'fan': {
                'id': 0,
                'settings': {
                    'enabled': True,
                    'speed_percent': 100
                }
            }
        },
        {
            'fan': {
                'id': 1,
                'settings': {
                    'enabled': True,
                    'speed_percent': 100
                }
            }
        },
        {
            'fan': {
                'id': 2,
                'settings': {
                    'enabled': True,
                    'speed_percent': 100
                }
            }
        }
    ]
}
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
fan_list = response['fans']
fan_count = len(fan_list)
assert(fan_count == 3), f'Found {fan_count} fan(s), expected 3'
for i in range(fan_count):
    fan = fan_list[i]['fan']
    fan_id = fan['id']
    assert(fan_id == i), f'Found "id": {fan_id}, expected {i}'
    fan_enabled = fan['settings']['enabled']
    assert fan_enabled, 'found "enabled": false, expected true'
    fan_speed = fan['settings']['speed_percent']
    assert(fan_speed == 100), f'found "speed_percent": {fan_speed}, expected 100'
fan_accelerating = True
start = time.perf_counter()
while fan_accelerating:
    assert (time.perf_counter() - start < FAN_SETTINGS_TIMEOUT_SECS), f'timeout adjusting fan settings'
    time.sleep(1)
    fan_accelerating = False
    response = json.loads(requests.get(f'{baseURL}fans/rpm').text)
    fan_list = response['fans']
    fan_count = len(fan_list)
    for i in range(fan_count):
        fan_rpm = fan_list[i]['fan']['rpm']
        if fan_rpm > fan_rpms[i]:
            fan_rpms[i] = fan_rpm
            fan_accelerating = True
requestBody['fans'][0]['fan']['settings']['speed_percent'] = 50
requestBody['fans'][1]['fan']['settings']['speed_percent'] = 50
requestBody['fans'][2]['fan']['settings']['speed_percent'] = 50
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
fan_decelerating = True
start = time.perf_counter()
while fan_decelerating:
    assert (time.perf_counter() - start < FAN_SETTINGS_TIMEOUT_SECS), f'timeout adjusting fan settings'
    time.sleep(1)
    fan_decelerating = False
    response = json.loads(requests.get(f'{baseURL}fans/rpm').text)
    fan_list = response['fans']
    fan_count = len(fan_list)
    for i in range(fan_count):
        fan_rpm = fan_list[i]['fan']['rpm']
        if fan_rpm < fan_rpms[i]:
            fan_rpms[i] = fan_rpm
            fan_decelerating = True
requestBody['fans'][0]['fan']['settings']['enabled'] = False
requestBody['fans'][1]['fan']['settings']['enabled'] = False
requestBody['fans'][2]['fan']['settings']['enabled'] = False
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
fan_decelerating = True
start = time.perf_counter()
while fan_decelerating:
    assert (time.perf_counter() - start < FAN_SETTINGS_TIMEOUT_SECS), f'timeout adjusting fan settings'
    time.sleep(1)
    fan_decelerating = False
    response = json.loads(requests.get(f'{baseURL}fans/rpm').text)
    fan_list = response['fans']
    fan_count = len(fan_list)
    for i in range(fan_count):
        fan_rpm = fan_list[i]['fan']['rpm']
        if fan_rpm < fan_rpms[i]:
            fan_rpms[i] = fan_rpm
            fan_decelerating = True
for i in range(fan_count):
    assert(fan_rpms[i] == 0), f'found "rpms": {fan_rpms[i]}, expected 0'
print('passed')

for i in range(fan_count):

    print(f'testing Get Fan {i}...', end='', flush=True)
    requestURL = f'{baseURL}fan/{i}'
    response = requests.get(requestURL)
    status_code = response.status_code
    assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    fan = response['fan']
    fan_id = fan['id']
    assert(fan_id == i), f'Found "id": {fan_id}, expected {i}'
    pin_count = fan['type']['pins']
    assert(pin_count == fan_pins[i]), f'Found "pins": {pin_count}, expected {fan_pins[i]}'
    volts_dc = fan['type']['vdc']
    assert(volts_dc == fan_vdcs[i]), f'Found "vdc": {volts_dc}, expected {fan_vdcs[i]}'
    speed_ctrl = fan['type']['speed_ctrl']
    assert(speed_ctrl == fan_speedctrls[i]), f'Found "speed_ctrl": {speed_ctrl}, expected {fan_speedctrls[i]}'
    fan_enabled = fan['settings']['enabled']
    assert not fan_enabled, f'Found "enabled": true, expected false'
    fan_speed = fan['settings']['speed_percent']
    assert (0 <= fan_speed <= 100), f'found "speed_percent": {fan_speed}, expected 10 - 100'
    fan_rpm = fan['rpm']
    assert (fan_rpm == 0), f'found "rpm": {fan_rpm}, expected 0'
    print('passed')

    print(f'testing Get Fan {i} Type...', end='', flush=True)
    requestURL = f'{baseURL}fan/{i}/type'
    response = requests.get(requestURL)
    status_code = response.status_code
    assert(status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    fan = response['fan']
    fan_id = fan['id']
    assert(fan_id == i), f'Found "id": {fan_id}, expected {i}'
    pin_count = fan['type']['pins']
    assert(pin_count == fan_pins[i]), f'Found "pins": {pin_count}, expected {fan_pins[i]}'
    volts_dc = fan['type']['vdc']
    assert(volts_dc == fan_vdcs[i]), f'Found "vdc": {volts_dc}, expected {fan_vdcs[i]}'
    speed_ctrl = fan['type']['speed_ctrl']
    assert(speed_ctrl == fan_speedctrls[i]), f'Found "speed_ctrl": {speed_ctrl}, expected {fan_speedctrls[i]}'
    print('passed')

    print(f'testing Get Fan {i} Settings...', end='', flush=True)
    requestURL = f'{baseURL}fan/{i}/settings'
    response = requests.get(requestURL)
    status_code = response.status_code
    assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    fan = response['fan']
    fan_id = fan['id']
    assert(fan_id == i), f'Found "id": {fan_id}, expected {i}'
    fan_enabled = fan['settings']['enabled']
    assert not fan_enabled, f'Found "enabled": true, expected false'
    fan_speed = fan['settings']['speed_percent']
    assert (fan_speed == 0), f'found "speed_percent": {fan_speed}, expected 0'
    print('passed')

    print(f'testing Get Fan {i} RPM...', end='', flush=True)
    requestURL = f'{baseURL}fan/{i}'
    response = requests.get(requestURL)
    status_code = response.status_code
    assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    fan = response['fan']
    fan_id = fan['id']
    assert(fan_id == i), f'Found "id": {fan_id}, expected {i}'
    fan_rpm = fan['rpm']
    assert (fan_rpm == 0), f'found "rpm": {fan_rpm}, expected 0'
    print('passed')

    print(f'testing Set Fan {i} Settings...', end='', flush=True)
    requestURL = f'{baseURL}fan/{i}/settings'
    requestBody = {
        'fan': {
            'id': i,
            'settings': {
                'enabled': True,
                'speed_percent': 100
            }
        }
    }
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
    response = json.loads(response.text)
    timestamp = response['timestamp']
    fan = response['fan']
    fan_id = fan['id']
    assert(fan_id == i), f'Found "id": {fan_id}, expected {i}'
    fan_enabled = fan['settings']['enabled']
    assert fan_enabled, 'found "enabled": false, expected true'
    fan_speed = fan['settings']['speed_percent']
    assert(fan_speed == 100), f'found "speed_percent": {fan_speed}, expected 100'
    fan_accelerating = True
    start = time.perf_counter()
    while fan_accelerating:
        assert (time.perf_counter() - start < FAN_SETTINGS_TIMEOUT_SECS), f'timeout adjusting fan settings'
        time.sleep(1)
        fan_accelerating = False
        response = json.loads(requests.get(f'{baseURL}fan/{i}/rpm').text)
        fan_rpm = response['fan']['rpm']
        if fan_rpm > fan_rpms[i]:
            fan_rpms[i] = fan_rpm
            fan_accelerating = True
    requestBody['fan']['settings']['speed_percent'] = 50
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
    fan_decelerating = True
    start = time.perf_counter()
    while fan_decelerating:
        assert (time.perf_counter() - start < FAN_SETTINGS_TIMEOUT_SECS), f'timeout adjusting fan settings'
        time.sleep(1)
        fan_decelerating = False
        response = json.loads(requests.get(f'{baseURL}fan/{i}/rpm').text)
        fan_rpm = response['fan']['rpm']
        if fan_rpm < fan_rpms[i]:
            fan_rpms[i] = fan_rpm
            fan_decelerating = True
    requestBody['fan']['settings']['enabled'] = False
    response = requests.put(requestURL, json=requestBody)
    status_code = response.status_code
    assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
    fan_decelerating = True
    start = time.perf_counter()
    while fan_decelerating:
        assert (time.perf_counter() - start < FAN_SETTINGS_TIMEOUT_SECS), f'timeout adjusting fan settings'
        time.sleep(1)
        fan_decelerating = False
        response = json.loads(requests.get(f'{baseURL}fan/{i}/rpm').text)
        fan_rpm = response['fan']['rpm']
        if fan_rpm < fan_rpms[i]:
            fan_rpms[i] = fan_rpm
            fan_decelerating = True
    assert(fan_rpms[i] == 0), f'found "rpm": {fan_rpms[i]}, expected 0'
    print('passed')

print('testing Get Heater Power...', end='', flush=True)
requestURL = f'{baseURL}heater/power'
response = requests.get(requestURL)
status_code = response.status_code
assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
power_percent = response['heater']['power_percent']
assert (0 <= power_percent <= 100), f'found "power_percent": {power_percent}, expected 0 - 100'
print('passed')

print('testing Set Heater Power...', end='', flush=True)
requestURL = f'{baseURL}heater/power'
requestBody = {
    'heater': {
        'power_percent': 100
    }
}
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
timestamp = response['timestamp']
power_percent = response['heater']['power_percent']
assert (power_percent == 100), f'found "power_percent": {power_percent}, expected 100'
response = requests.get(requestURL)
status_code = response.status_code
assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
power_percent = response['heater']['power_percent']
assert (power_percent == 100), f'found "power_percent": {power_percent}, expected 100'
requestBody['heater']['power_percent'] = 50
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
response = requests.get(requestURL)
status_code = response.status_code
assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
power_percent = response['heater']['power_percent']
assert (power_percent == 50), f'found "power_percent": {power_percent}, expected 50'
requestBody['heater']['power_percent'] = 0
response = requests.put(requestURL, json=requestBody)
status_code = response.status_code
assert(status_code == 200), f'PUT {requestURL} returned {status_code}, expected 200'
response = requests.get(requestURL)
status_code = response.status_code
assert (status_code == 200), f'GET {requestURL} returned {status_code}, expected 200'
response = json.loads(response.text)
power_percent = response['heater']['power_percent']
assert (power_percent == 0), f'found "power_percent": {power_percent}, expected 0'
print('passed')

print('\nAll tests passed successfully.')
