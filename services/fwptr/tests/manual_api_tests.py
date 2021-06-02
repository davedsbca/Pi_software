import json
import requests
import sys
import time

FILTERWHEEL_MOTION_TIMEOUT_SECS = 10.0

if len(sys.argv) != 2:
    print(f'usage: {sys.argv[0]}, <host>\n  where host = API server hostname or IP address')
    sys.exit()

host = sys.argv[1]
baseURL = f'http://{host}/'

print('''
0m4 Pi Controller Web API Test

The purpose of this test is to verify the proper behavior of all web API endpoints
This test presumes there are exactly two mechanically sound filter wheels
properly configured and connected to the Pi controller board.

''')

filterwheel_positions = [0, 0]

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

print('\nAll tests passed successfully.')
