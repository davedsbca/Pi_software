import datetime
import threading

from flask import Flask, request, Response, abort, jsonify
from PY_Motion.main import PMDAxisInterface
from spidev import SpiDev
from filterwheel import Filterwheel

app = Flask(__name__)
pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA0', 115200)
pmd_lock = threading.Lock()
spi = SpiDev()
spi.open(0, 1)
spi.max_speed_hz = 8333333
spi_lock = threading.Lock()
filterwheel = Filterwheel.get_filterwheels(pmd, pmd_lock, spi, spi_lock)
fw_count = len(filterwheel)
max_fw_id = fw_count - 1


def get_timestamp() -> str:
    now = datetime.datetime.utcnow()
    return f'{now:%Y-%m-%dT%H:%M:%S}.{now.microsecond/1000:03.0f}Z'


def bad_request(msg: str) -> Response:
    response = jsonify({'errmsg': msg})
    response.status_code = 400
    return response


def object_not_found(key: str) -> Response:
    return bad_request(f'JSON object "{key}" not found')


def integer_not_found(key: str) -> Response:
    return bad_request(f'JSON integer "{key}" not found')


def bool_not_found(key: str) -> Response:
    return bad_request(f'JSON bool "{key}" not found')


def is_not_object(key: str) -> Response:
    return bad_request(f'JSON value "{key}" is not an object')


def is_not_array(key: str) -> Response:
    return bad_request(f'JSON value "{key}" is not an array')


def is_not_integer(key: str) -> Response:
    return bad_request(f'JSON value "{key}" is not an integer')


def is_not_bool(key: str) -> Response:
    return bad_request(f'JSON value "{key}" is not a bool')


def bad_integer_value(key: str, expected: int, received: int) -> Response:
    return bad_request(f'JSON "{key}": expected {expected}, received {received}')


def integer_out_of_range(key: str, expected: int, range_lo: int, range_hi) -> Response:
    return bad_request(f'JSON "{key}": value {expected} out of range {range_lo} - {range_hi}')


def resource_busy(resource: dict) -> Response:
    response = jsonify(resource)
    response.status_code = 409
    return response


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
    fw = filterwheel[fw_id]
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
    fw = filterwheel[fw_id]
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


@app.route('/filterwheel/<int:fw_id>/homing', methods=['GET', 'PUT'])
def filterwheel_homing(fw_id: int):
    if fw_id < 0 or fw_id > max_fw_id:
        abort(404)
    fw = filterwheel[fw_id]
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
                filterwheel_homing_dict['timestamp'] = get_timestamp()
                fw_dict = filterwheel_homing_dict['filterwheel']
                fw_dict['id'] = fw_id
                fw_dict['homing'] = True
                return resource_busy(filterwheel_homing_dict)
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


@app.route('/filterwheel/<int:fw_id>/position', methods=['GET', 'PUT'])
def filterwheel_position(fw_id: int):
    if fw_id < 0 or fw_id > max_fw_id:
        abort(404)
    fw = filterwheel[fw_id]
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
            return bool_not_found('homing')
        position = fw_dict['position']
        if not isinstance(position, int):
            return is_not_integer('position')
        if position < -1 or position > fw.filter_positions:
            return integer_out_of_range('position', position, -1, fw.filter_positions)
        if position > 0:
            if not fw.change_position(position, False):
                filterwheel_position_dict['timestamp'] = get_timestamp()
                fw_dict = filterwheel_position_dict['filterwheel']
                fw_dict['id'] = fw_id
                fw_dict['position'] = 808
                return resource_busy(filterwheel_position_dict)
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
    fw = filterwheel[fw_id]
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
for id_fw, ref_fw in enumerate(filterwheel):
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
    for fw_id, fw in enumerate(filterwheel):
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
for id_fw, ref_fw in enumerate(filterwheel):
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
            fw_list = all_filterwheels_homing_dict['filterwheels']
            all_filterwheels_homing_dict['timestamp'] = get_timestamp()
            for fw_id in range(fw_count):
                fw_list[fw_id]['filterwheel']['homing'] = home_list[fw_id]
            return resource_busy(all_filterwheels_homing_dict)
    fw_list = all_filterwheels_homing_dict['filterwheels']
    all_filterwheels_homing_dict['timestamp'] = get_timestamp()
    for fw_id, fw in enumerate(filterwheel):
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
        for fw_id, fw in enumerate(filterwheel):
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
            if position < -1 or position > fw.filter_positions:
                return integer_out_of_range('position', position, -1, fw.filter_positions)
            position_list[fw_id] = position
        if not Filterwheel.position_or_stop_all(position_list, bidirectional_list):
            fw_list = all_filterwheel_positions_dict['filterwheels']
            all_filterwheel_positions_dict['timestamp'] = get_timestamp()
            for fw_id in range(fw_count):
                fw_list[fw_id]['filterwheel']['position'] = position_list[fw_id]
            return resource_busy(all_filterwheel_positions_dict)
    fw_list = all_filterwheel_positions_dict['filterwheels']
    all_filterwheel_positions_dict['timestamp'] = get_timestamp()
    for fw_id, fw in enumerate(filterwheel):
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
    for fw_id, fw in enumerate(filterwheel):
        temperature, humidity = fw.get_environment()
        fw_dict = fw_list[fw_id]['filterwheel']['environment']
        fw_dict['temperature'] = temperature
        fw_dict['humidity'] = humidity
    return all_filterwheel_environs_dict


del list_fw
del id_fw
del ref_fw
