from datetime import datetime, timezone
from http import HTTPStatus
import logging
import os
import sys
import time

from flask import Flask, request, Response, abort, jsonify
from PY_Motion.main import PMDAxisInterface
from fpga import FPGAInterface
from system import System
from filterwheel import Filterwheel

log = logging.getLogger()
if 'unittest' not in sys.modules.keys():
    log.setLevel(os.environ.get('LOGLEVEL', 'INFO'))
    formatter = logging.Formatter('%(asctime)s %(message)s', style='%')
    formatter.converter = time.gmtime
    formatter.default_time_format = '%Y-%m-%dT%H:%M:%S'
    formatter.default_msec_format = '%s.%03dZ'
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    log.addHandler(handler)

app = Flask(__name__)
logging.getLogger('werkzeug').disabled = True

fpga = FPGAInterface()
pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)

filterwheels = Filterwheel.get_filterwheels(pmd, fpga)
fw_count = len(filterwheels)
max_fw_id = fw_count - 1

system = System.get_system(fpga)


def get_timestamp() -> str:
    now = datetime.now(tz=timezone.utc)
    return f'{now:%Y-%m-%dT%H:%M:%S}.{now.microsecond/1000:03.0f}Z'


def bad_request(msg: str) -> Response:
    response = jsonify({'errmsg': msg})
    response.status_code = 400
    return response


def object_not_found(key: str) -> Response:
    return bad_request(f"JSON object '{key}' not found")


def integer_not_found(key: str) -> Response:
    return bad_request(f"JSON integer '{key}' not found")


def bool_not_found(key: str) -> Response:
    return bad_request(f"JSON bool '{key}' not found")


def float_not_found(key: str) -> Response:
    return bad_request(f"JSON float '{key}' not found")


def string_not_found(key: str) -> Response:
    return bad_request(f"JSON string '{key}' not found")


def is_not_object(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not an object")


def is_not_array(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not an array")


def is_not_integer(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not an integer")


def is_not_bool(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not a bool")


def is_not_float(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not a float")


def is_not_string(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not a string")


def bad_integer_value(key: str, expected: int, received: int) -> Response:
    return bad_request(f"JSON '{key}': expected {expected}, received {received}")


def integer_out_of_range(key: str, received: int, range_lo: int, range_hi: int) -> Response:
    return bad_request(f"JSON '{key}': value {received} out of range {range_lo} - {range_hi}")


def bad_bool_value(key: str, expected: bool, received: bool) -> Response:
    return bad_request(f"JSON '{key}': expected {expected}, received {received}")


def float_out_of_range(key: str, received: float, range_lo: float, range_hi: float) -> Response:
    return bad_request(f"JSON '{key}': value {received} out of range {range_lo} - {range_hi}")


def invalid_string_value(key: str, received: str, expected: list) -> Response:
    return bad_request(f"JSON '{key}': value '{received}' not one of {expected}")


def bad_array_length(key: str, expected: int, received: int) -> Response:
    return bad_request(f"JSON '{key}': expected {expected} elements, recevied {received}")


def resource_busy(resource: dict) -> Response:
    response = jsonify(resource)
    response.status_code = 409
    return response


@app.before_request
def log_request():
    msg = f'{request.headers.get("X-Forwarded-For", request.remote_addr)} {request.method} {request.url}'
    if request.method == 'PUT':
        log.info(msg)
        if request.is_json:
            log.info(request.data)
    else:
        log.debug(msg)


filterwheel_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheel': {
        'id': 0,
        'type': {
            'positions': 0
        },
        'homing': True,
        'position': -1,
        'environment': {
            'temperature': 0.0,
            'humidity': 0.0
        }
    }
}


@app.route('/filterwheel/<int:fw_id>', methods=['GET'])
def get_filterwheel(fw_id: int):
    if fw_id < 0 or fw_id > max_fw_id:
        abort(404)
    fw = filterwheels[fw_id]
    filterwheel_dict['timestamp'] = get_timestamp()
    position, temperature, humidity = fw.get_status()
    fw_dict = filterwheel_dict['filterwheel']
    fw_dict['id'] = fw_id
    fw_dict['type']['positions'] = fw.filter_positions
    fw_dict['homing'] = position == 808
    fw_dict['position'] = position
    fw_dict = fw_dict['environment']
    fw_dict['temperature'] = temperature
    fw_dict['humidity'] = humidity
    return filterwheel_dict


filterwheel_type_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheel': {
        'id': 0,
        'type': {
            'positions': 0
        }
    }
}


@app.route('/filterwheel/<int:fw_id>/type', methods=['GET'])
def get_filterwheel_type(fw_id: int):
    if fw_id < 0 or fw_id > max_fw_id:
        abort(404)
    fw = filterwheels[fw_id]
    filterwheel_type_dict['timestamp'] = get_timestamp()
    fw_dict = filterwheel_type_dict['filterwheel']
    fw_dict['id'] = fw_id
    fw_dict['type']['positions'] = fw.filter_positions
    return filterwheel_type_dict


filterwheel_homing_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheel': {
        'id': 0,
        'homing': True
    }
}

filterwheel_homing_busy_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'filterwheel is currently in motion',
    'filterwheel': {
        'id': 0,
        'homing': True
    }
}


@app.route('/filterwheel/<int:fw_id>/homing', methods=['GET', 'PUT'])
def filterwheel_homing(fw_id: int):
    if fw_id < 0 or fw_id > max_fw_id:
        abort(404)
    fw = filterwheels[fw_id]
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'filterwheel' not in request_dict:
            return object_not_found('filterwheel')
        fw_dict = request_dict['filterwheel']
        if not isinstance(fw_dict, dict):
            return is_not_object('filterwheel')
        if 'id' not in fw_dict:
            return integer_not_found('id')
        idnum = fw_dict['id']
        if not isinstance(idnum, int):
            return is_not_integer('id')
        if idnum != fw_id:
            return bad_integer_value('id', fw_id, idnum)
        if 'homing' not in fw_dict:
            return bool_not_found('homing')
        homing = fw_dict['homing']
        if not isinstance(homing, bool):
            return is_not_bool('homing')
        if homing:
            if not fw.home():
                filterwheel_homing_busy_dict['timestamp'] = get_timestamp()
                fw_dict = filterwheel_homing_busy_dict['filterwheel']
                fw_dict['id'] = fw_id
                return resource_busy(filterwheel_homing_busy_dict)
        else:
            fw.stop()
    filterwheel_homing_dict['timestamp'] = get_timestamp()
    fw_dict = filterwheel_homing_dict['filterwheel']
    fw_dict['id'] = fw_id
    fw_dict['homing'] = fw.get_position() == 808
    return filterwheel_homing_dict


filterwheel_position_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheel': {
        'id': 0,
        'position': -1
    }
}

filterwheel_position_busy_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'filterwheel is currently in motion',
    'filterwheel': {
        'id': 0,
        'position': 808
    }
}


@app.route('/filterwheel/<int:fw_id>/position', methods=['GET', 'PUT'])
def filterwheel_position(fw_id: int):
    if fw_id < 0 or fw_id > max_fw_id:
        abort(404)
    fw = filterwheels[fw_id]
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'filterwheel' not in request_dict:
            return object_not_found('filterwheel')
        fw_dict = request_dict['filterwheel']
        if not isinstance(fw_dict, dict):
            return is_not_object('filterwheel')
        if 'id' not in fw_dict:
            return integer_not_found('id')
        idnum = fw_dict['id']
        if not isinstance(idnum, int):
            return is_not_integer('id')
        if idnum != fw_id:
            return bad_integer_value('id', fw_id, idnum)
        if 'position' not in fw_dict:
            return integer_not_found('position')
        position = fw_dict['position']
        if not isinstance(position, int):
            return is_not_integer('position')
        if position < -1 or position >= fw.filter_positions:
            return integer_out_of_range('position', position, -1, fw.filter_positions - 1)
        bidirectionally = False
        if 'shortest_path' in fw_dict:
            bidirectionally = fw_dict['shortest_path']
            if not isinstance(bidirectionally, bool):
                return is_not_bool('shortest_path')
        if position >= 0:
            if not fw.change_position(position, bidirectionally):
                filterwheel_position_busy_dict['timestamp'] = get_timestamp()
                fw_dict = filterwheel_position_busy_dict['filterwheel']
                fw_dict['id'] = fw_id
                return resource_busy(filterwheel_position_busy_dict)
        else:
            fw.stop()
    filterwheel_position_dict['timestamp'] = get_timestamp()
    fw_dict = filterwheel_position_dict['filterwheel']
    fw_dict['id'] = fw_id
    fw_dict['position'] = fw.get_position()
    return filterwheel_position_dict


filterwheel_environ_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheel': {
        'id': 0,
        'environment': {
            'temperature': 0.0,
            'humidity': 0.0
        }
    }
}


@app.route('/filterwheel/<int:fw_id>/environment', methods=['GET'])
def get_filterwheel_environ(fw_id: int):
    if fw_id < 0 or fw_id > max_fw_id:
        abort(404)
    fw = filterwheels[fw_id]
    filterwheel_environ_dict['timestamp'] = get_timestamp()
    temperature, humidity = fw.get_environment()
    fw_dict = filterwheel_environ_dict['filterwheel']
    fw_dict['id'] = fw_id
    fw_dict = fw_dict['environment']
    fw_dict['temperature'] = temperature
    fw_dict['humidity'] = humidity
    return filterwheel_environ_dict


all_filterwheels_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': []
}
list_fw = all_filterwheels_dict['filterwheels']
for id_fw, ref_fw in enumerate(filterwheels):
    list_fw.append(
        {'filterwheel': {
            'id': id_fw,
            'type': {
                'positions': ref_fw.filter_positions
            },
            'homing': True,
            'position': -1,
            'environment': {
                'temperature': 0.0,
                'humidity': 0.0
        }}}
    )


@app.route('/filterwheels', methods=['GET'])
def get_all_filterwheels():
    fw_list = all_filterwheels_dict['filterwheels']
    all_filterwheels_dict['timestamp'] = get_timestamp()
    for fw_id, fw in enumerate(filterwheels):
        position, temperature, humidity = fw.get_status()
        fw_dict = fw_list[fw_id]['filterwheel']
        fw_dict['homing'] = position == 808
        fw_dict['position'] = position
        fw_dict = fw_dict['environment']
        fw_dict['temperature'] = temperature
        fw_dict['humidity'] = humidity
    return all_filterwheels_dict


all_filterwheel_types_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': []
}
list_fw = all_filterwheel_types_dict['filterwheels']
for id_fw, ref_fw in enumerate(filterwheels):
    list_fw.append(
        {'filterwheel': {
            'id': id_fw,
            'type': {
                'positions': ref_fw.filter_positions
        }}}
    )


@app.route('/filterwheels/type', methods=['GET'])
def get_all_filterwheel_types():
    all_filterwheel_types_dict['timestamp'] = get_timestamp()
    return all_filterwheel_types_dict


all_filterwheels_homing_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': []
}
list_fw = all_filterwheels_homing_dict['filterwheels']
for id_fw in range(fw_count):
    list_fw.append(
        {'filterwheel': {
            'id': id_fw,
            'homing': True
        }}
    )

all_filterwheels_homing_busy_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'filterwheel is currently in motion',
    'filterwheels': []
}
list_fw = all_filterwheels_homing_busy_dict['filterwheels']
for id_fw in range(fw_count):
    list_fw.append(
        {'filterwheel': {
            'id': id_fw,
            'homing': True
        }}
    )


@app.route('/filterwheels/homing', methods=['GET', 'PUT'])
def all_filterwheels_homing():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'filterwheels' not in request_dict:
            return object_not_found('filterwheels')
        fw_list = request_dict['filterwheels']
        if not isinstance(fw_list, list):
            return is_not_array('filterwheels')
        home_list = [False] * fw_count
        for fw_id in range(fw_count):
            fw_dict = fw_list[fw_id]['filterwheel']
            if not isinstance(fw_dict, dict):
                return is_not_object('filterwheel')
            if 'id' not in fw_dict:
                return integer_not_found('id')
            idnum = fw_dict['id']
            if not isinstance(idnum, int):
                return is_not_integer('id')
            if idnum != fw_id:
                return bad_integer_value('id', fw_id, idnum)
            if 'homing' not in fw_dict:
                return bool_not_found('homing')
            homing = fw_dict['homing']
            if not isinstance(homing, bool):
                return is_not_bool('homing')
            home_list[fw_id] = homing
        if not Filterwheel.home_or_stop_all(home_list):
            fw_list = all_filterwheels_homing_busy_dict['filterwheels']
            all_filterwheels_homing_busy_dict['timestamp'] = get_timestamp()
            for fw_id in range(fw_count):
                fw_list[fw_id]['filterwheel']['homing'] = home_list[fw_id]
            return resource_busy(all_filterwheels_homing_busy_dict)
    fw_list = all_filterwheels_homing_dict['filterwheels']
    all_filterwheels_homing_dict['timestamp'] = get_timestamp()
    for fw_id, fw in enumerate(filterwheels):
        fw_list[fw_id]['filterwheel']['homing'] = fw.get_position() == 808
    return all_filterwheels_homing_dict


all_filterwheel_positions_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': []
}
list_fw = all_filterwheel_positions_dict['filterwheels']
for id_fw in range(fw_count):
    list_fw.append(
        {'filterwheel': {
            'id': id_fw,
            'position': -1
        }}
    )

all_filterwheel_positions_busy_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'filterwheel is currently in motion',
    'filterwheels': []
}
list_fw = all_filterwheel_positions_busy_dict['filterwheels']
for id_fw in range(fw_count):
    list_fw.append(
        {'filterwheel': {
            'id': id_fw,
            'position': -1
        }}
    )


@app.route('/filterwheels/position', methods=['GET', 'PUT'])
def all_filterwheel_positions():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'filterwheels' not in request_dict:
            return object_not_found('filterwheels')
        fw_list = request_dict['filterwheels']
        if not isinstance(fw_list, list):
            return is_not_array('filterwheels')
        position_list = [0] * fw_count
        bidirectional_list = [False] * fw_count
        for fw_id, fw in enumerate(filterwheels):
            fw_dict = fw_list[fw_id]['filterwheel']
            if not isinstance(fw_dict, dict):
                return is_not_object('filterwheel')
            if 'id' not in fw_dict:
                return integer_not_found('id')
            idnum = fw_dict['id']
            if not isinstance(idnum, int):
                return is_not_integer('id')
            if idnum != fw_id:
                return bad_integer_value('id', fw_id, idnum)
            if 'position' not in fw_dict:
                return integer_not_found('position')
            position = fw_dict['position']
            if not isinstance(position, int):
                return is_not_integer('position')
            if position < -1 or position >= fw.filter_positions:
                return integer_out_of_range('position', position, -1, fw.filter_positions - 1)
            position_list[fw_id] = position
            if 'shortest_path' in fw_dict:
                bidirectionally = fw_dict['shortest_path']
                if not isinstance(bidirectionally, bool):
                    return is_not_bool('shortest_path')
                bidirectional_list[fw_id] = bidirectionally
        if not Filterwheel.position_or_stop_all(position_list, bidirectional_list):
            fw_list = all_filterwheel_positions_busy_dict['filterwheels']
            all_filterwheel_positions_busy_dict['timestamp'] = get_timestamp()
            for fw_id, fw in enumerate(filterwheels):
                fw_list[fw_id]['filterwheel']['position'] = fw.get_position()
            return resource_busy(all_filterwheel_positions_busy_dict)
    fw_list = all_filterwheel_positions_dict['filterwheels']
    all_filterwheel_positions_dict['timestamp'] = get_timestamp()
    for fw_id, fw in enumerate(filterwheels):
        fw_list[fw_id]['filterwheel']['position'] = fw.get_position()
    return all_filterwheel_positions_dict


all_filterwheel_environs_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': []
}
list_fw = all_filterwheel_environs_dict['filterwheels']
for id_fw in range(fw_count):
    list_fw.append(
        {'filterwheel': {
            'id': id_fw,
            'environment': {
                'temperature': 0.0,
                'humidity': 0.0,
        }}}
    )


@app.route('/filterwheels/environment', methods=['GET'])
def get_all_filterwheel_environs():
    fw_list = all_filterwheel_environs_dict['filterwheels']
    all_filterwheel_environs_dict['timestamp'] = get_timestamp()
    for fw_id, fw in enumerate(filterwheels):
        temperature, humidity = fw.get_environment()
        fw_dict = fw_list[fw_id]['filterwheel']['environment']
        fw_dict['temperature'] = temperature
        fw_dict['humidity'] = humidity
    return all_filterwheel_environs_dict


all_filterwheel_sensors_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': []
}
list_fw = all_filterwheel_sensors_dict['filterwheels']
for id_fw in range(fw_count):
    list_fw.append(
        {'filterwheel': {
            'id': id_fw,
            'sensors': ' -  -  -  -  -  -  -  -- ----'
        }}
    )


@app.route('/filterwheels/sensors', methods=['GET'])
def get_all_filterwheel_sensors():
    fw_list = all_filterwheel_sensors_dict['filterwheels']
    all_filterwheel_sensors_dict['timestamp'] = get_timestamp()
    for fw_id, fw in enumerate(filterwheels):
        fw_list[fw_id]['filterwheel']['sensors'] = fw.get_sensors()
    return all_filterwheel_sensors_dict


del list_fw
del id_fw
del ref_fw


status_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'name': 'fwptr',
    'software': '0.0.0',
    'firmware': '0.0.0',
    'time': 'Thu Jan  1 00:00:00 UTC 1970',
    'uptime': '0d 0h 0m 0s',
    'mem_total': 0,
    'mem_free': 0,
    'mem_avail': 0,
    'swap_total': 0,
    'swap_free': 0,
    'load_avg_1m': 0.0,
    'load_avg_5m': 0.0,
    'load_avg_15m': 0.0,
    'cpu_temp': 0.0,
    'resources': [
        'filterwheels'
    ]
}


@app.route('/status', methods=['GET'])
def status():
    status_dict['timestamp'] = get_timestamp()
    return system.get_current_status(status_dict)


@app.after_request
def log_response(response):
    ip = request.headers.get("X-Forwarded-For", request.remote_addr)
    msg = f'{ip} {response.status_code} {HTTPStatus(response.status_code).name}'
    if request.method == 'PUT':
        log.info(msg)
        if response.is_json:
            log.info(response.data)
    else:
        log.debug(msg)
        if response.is_json:
            log.debug(response.data)
    return response

if __name__ == '__main__':
    app.run(host='0.0.0.0')
