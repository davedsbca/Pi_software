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
from shutter import Shutter, SHUTTER_MAX_EXPOSURE_SECS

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
shutter = Shutter.get_shutter(pmd)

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


def resource_conflict(resource: dict) -> Response:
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
            'positions': 8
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
    if fw_id < 0 or fw_id > 2:
        abort(404)
    fw = filterwheels[fw_id]
    filterwheel_dict['timestamp'] = get_timestamp()
    position, temperature, humidity = fw.get_status()
    fw_dict = filterwheel_dict['filterwheel']
    fw_dict['id'] = fw_id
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
            'positions': 8
        }
    }
}


@app.route('/filterwheel/<int:fw_id>/type', methods=['GET'])
def get_filterwheel_type(fw_id: int):
    if fw_id < 0 or fw_id > 2:
        abort(404)
    filterwheel_type_dict['timestamp'] = get_timestamp()
    filterwheel_type_dict['filterwheel']['id'] = fw_id
    return filterwheel_type_dict


filterwheel_homing_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheel': {
        'id': 0,
        'homing': True
    }
}

filterwheel_homing_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'filterwheel is currently in motion',
    'filterwheel': {
        'id': 0,
        'homing': True
    }
}


@app.route('/filterwheel/<int:fw_id>/homing', methods=['GET', 'PUT'])
def filterwheel_homing(fw_id: int):
    if fw_id < 0 or fw_id > 2:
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
        if shutter.get_exposing():
            filterwheel_homing_error_dict['timestamp'] = get_timestamp()
            filterwheel_homing_error_dict['errmsg'] = 'exposure in progress'
            filterwheel_homing_error_dict['filterwheel']['id'] = fw_id
            return resource_conflict(filterwheel_homing_error_dict)
        if homing:
            if not fw.home():
                filterwheel_homing_error_dict['timestamp'] = get_timestamp()
                filterwheel_homing_error_dict['errmsg'] = 'filterwheel is currently in motion'
                filterwheel_homing_error_dict['filterwheel']['id'] = fw_id
                return resource_conflict(filterwheel_homing_error_dict)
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

filterwheel_position_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'filterwheel is currently in motion',
    'filterwheel': {
        'id': 0,
        'position': 808
    }
}


@app.route('/filterwheel/<int:fw_id>/position', methods=['GET', 'PUT'])
def filterwheel_position(fw_id: int):
    if fw_id < 0 or fw_id > 2:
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
        if shutter.get_exposing():
            filterwheel_position_error_dict['timestamp'] = get_timestamp()
            filterwheel_position_error_dict['errmsg'] = 'exposure in progress'
            filterwheel_position_error_dict['filterwheel']['id'] = fw_id
            return resource_conflict(filterwheel_position_error_dict)
        if position >= 0:
            if not fw.change_position(position):
                filterwheel_position_error_dict['timestamp'] = get_timestamp()
                filterwheel_position_error_dict['errmsg'] = 'filterwheel is currently in motion'
                filterwheel_position_error_dict['filterwheel']['id'] = fw_id
                return resource_conflict(filterwheel_position_error_dict)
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
    if fw_id < 0 or fw_id > 2:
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


filterwheel_config_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheel': {
        'id': 0,
        'disabled': False
    }
}


@app.route('/filterwheel/<int:fw_id>/config', methods=['GET'])
def get_filterwheel_config(fw_id: int):
    if fw_id < 0 or fw_id > 2:
        abort(404)
    fw = filterwheels[fw_id]
    filterwheel_config_dict['timestamp'] = get_timestamp()
    disabled = fw.get_config()
    fw_dict = filterwheel_config_dict['filterwheel']
    fw_dict['id'] = fw_id
    fw_dict['disabled'] = disabled
    return filterwheel_config_dict


all_filterwheels_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'type': {
                'positions': 8
            },
            'homing': True,
            'position': -1,
            'environment': {
                'temperature': 0.0,
                'humidity': 0.0
        }}},
        {'filterwheel': {
            'id': 1,
            'type': {
                'positions': 8
            },
            'homing': True,
            'position': -1,
            'environment': {
                'temperature': 0.0,
                'humidity': 0.0
        }}},
        {'filterwheel': {
            'id': 2,
            'type': {
                'positions': 8
            },
            'homing': True,
            'position': -1,
            'environment': {
                'temperature': 0.0,
                'humidity': 0.0
        }}}
    ]
}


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
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'type': {
                'positions': 8
        }}},
        {'filterwheel': {
            'id': 1,
            'type': {
                'positions': 8
        }}},
        {'filterwheel': {
            'id': 2,
            'type': {
                'positions': 8
        }}}
    ]
}


@app.route('/filterwheels/type', methods=['GET'])
def get_all_filterwheel_types():
    all_filterwheel_types_dict['timestamp'] = get_timestamp()
    return all_filterwheel_types_dict


all_filterwheels_homing_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'homing': True
        }},
        {'filterwheel': {
            'id': 1,
            'homing': True
        }},
        {'filterwheel': {
            'id': 2,
            'homing': True
        }}
    ]
}

all_filterwheels_homing_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'filterwheel is currently in motion',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'homing': True
        }},
        {'filterwheel': {
            'id': 1,
            'homing': True
        }},
        {'filterwheel': {
            'id': 2,
            'homing': True
        }}
    ]
}


@app.route('/filterwheels/homing', methods=['GET', 'PUT'])
def all_filterwheels_homing():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'filterwheels' not in request_dict:
            return object_not_found('filterwheels')
        fw_list = request_dict['filterwheels']
        if not isinstance(fw_list, list):
            return is_not_array('filterwheels')
        home_list = [False, False, False]
        for fw_id in range(3):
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
        if shutter.get_exposing():
            fw_list = all_filterwheels_homing_error_dict['filterwheels']
            all_filterwheels_homing_error_dict['timestamp'] = get_timestamp()
            all_filterwheels_homing_error_dict['errmsg'] = 'exposure in progress'
            all_filterwheels_homing_error_dict['filterwheel']['id'] = fw_id
            for fw_id in range(3):
                fw_list[fw_id]['filterwheel']['homing'] = False
            return resource_conflict(all_filterwheels_homing_error_dict)
        if not Filterwheel.home_or_stop_all(home_list):
            fw_list = all_filterwheels_homing_error_dict['filterwheels']
            all_filterwheels_homing_error_dict['timestamp'] = get_timestamp()
            all_filterwheels_homing_error_dict['errmsg'] = 'filterwheel is currently in motion'
            for fw_id in range(3):
                fw_list[fw_id]['filterwheel']['homing'] = home_list[fw_id]
            return resource_conflict(all_filterwheels_homing_error_dict)
    fw_list = all_filterwheels_homing_dict['filterwheels']
    all_filterwheels_homing_dict['timestamp'] = get_timestamp()
    for fw_id, fw in enumerate(filterwheels):
        fw_list[fw_id]['filterwheel']['homing'] = fw.get_position() == 808
    return all_filterwheels_homing_dict


all_filterwheel_positions_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'position': -1
        }},
        {'filterwheel': {
            'id': 1,
            'position': -1
        }},
        {'filterwheel': {
            'id': 2,
            'position': -1
        }}
    ]
}

all_filterwheel_positions_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'filterwheel is currently in motion',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'position': -1
        }},
        {'filterwheel': {
            'id': 1,
            'position': -1
        }},
        {'filterwheel': {
            'id': 2,
            'position': -1
        }}
    ]
}


@app.route('/filterwheels/position', methods=['GET', 'PUT'])
def all_filterwheel_positions():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'filterwheels' not in request_dict:
            return object_not_found('filterwheels')
        fw_list = request_dict['filterwheels']
        if not isinstance(fw_list, list):
            return is_not_array('filterwheels')
        position_list = [0, 0, 0]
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
        if shutter.get_exposing():
            fw_list = all_filterwheel_positions_error_dict['filterwheels']
            all_filterwheel_positions_error_dict['timestamp'] = get_timestamp()
            all_filterwheel_positions_error_dict['errmsg'] = 'exposure in progress'
            all_filterwheel_positions_error_dict['filterwheel']['id'] = fw_id
            for fw_id, fw in enumerate(filterwheels):
                fw_list[fw_id]['filterwheel']['position'] = fw.get_position()
            return resource_conflict(all_filterwheel_positions_error_dict)
        if not Filterwheel.position_or_stop_all(position_list):
            fw_list = all_filterwheel_positions_error_dict['filterwheels']
            all_filterwheel_positions_error_dict['timestamp'] = get_timestamp()
            all_filterwheel_positions_error_dict['errmsg'] = 'filterwheel is currently in motion'
            for fw_id, fw in enumerate(filterwheels):
                fw_list[fw_id]['filterwheel']['position'] = fw.get_position()
            return resource_conflict(all_filterwheel_positions_error_dict)
    fw_list = all_filterwheel_positions_dict['filterwheels']
    all_filterwheel_positions_dict['timestamp'] = get_timestamp()
    for fw_id, fw in enumerate(filterwheels):
        fw_list[fw_id]['filterwheel']['position'] = fw.get_position()
    return all_filterwheel_positions_dict


all_filterwheel_environs_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'environment': {
                'temperature': 0.0,
                'humidity': 0.0,
        }}},
        {'filterwheel': {
            'id': 1,
            'environment': {
                'temperature': 0.0,
                'humidity': 0.0,
        }}},
        {'filterwheel': {
            'id': 2,
            'environment': {
                'temperature': 0.0,
                'humidity': 0.0,
        }}}
    ]
}


@app.route('/filterwheels/environment', methods=['GET'])
def get_all_filterwheel_environs():
    fw_list = all_filterwheel_environs_dict['filterwheels']
    all_filterwheel_environs_dict['timestamp'] = get_timestamp()
    temperature, humidity = filterwheels[0].get_environment()
    for fw_id in range(3):
        fw_dict = fw_list[fw_id]['filterwheel']['environment']
        fw_dict['temperature'] = temperature
        fw_dict['humidity'] = humidity
    return all_filterwheel_environs_dict


all_filterwheel_configs_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'disabled': False
        }},
        {'filterwheel': {
            'id': 1,
            'disabled': False
        }},
        {'filterwheel': {
            'id': 2,
            'disabled': False
        }}
    ]
}


@app.route('/filterwheels/config', methods=['GET'])
def get_all_filterwheel_configs():
    fw_list = all_filterwheel_configs_dict['filterwheels']
    all_filterwheel_configs_dict['timestamp'] = get_timestamp()
    for fw_id, fw in enumerate(filterwheels):
        fw_dict = fw_list[fw_id]['filterwheel']
        fw_dict['disabled'] = fw.get_config()
    return all_filterwheel_configs_dict


shutter_status_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'shutter': {
        'exposing': True,
        'homing': True,
        'moving': True,
        'open': False,
        'position': 0.0
    }
}


@app.route('/shutter', methods=['GET'])
def get_shutter():
    shutter_status_dict['timestamp'] = get_timestamp()
    exposing, homing, moving, is_open, position = shutter.get_status()
    sh_dict = shutter_status_dict['shutter']
    sh_dict['exposing'] = exposing
    sh_dict['homing'] = homing
    sh_dict['moving'] = moving
    sh_dict['open'] = is_open
    sh_dict['position'] = position
    return shutter_status_dict


shutter_config_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'shutter': {
        'mechanical_zero_offset': 0.0,
        'open_position': 0.0,
        'close_1_position': 0.0,
        'close_2_position': 0.0
    }
}


@app.route('/shutter/config', methods=['GET'])
def get_shutter_config():
    shutter_config_dict['timestamp'] = get_timestamp()
    mechanical_zero_offset, open_position, close_1_position, close_2_position = shutter.get_config()
    sh_dict = shutter_config_dict['shutter']
    sh_dict['mechanical_zero_offset'] = mechanical_zero_offset
    sh_dict['open_position'] = open_position
    sh_dict['close_1_position'] = close_1_position
    sh_dict['close_2_position'] = close_2_position
    return shutter_config_dict


shutter_exposing_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'shutter': {
        'exposing': True
    }
}


@app.route('/shutter/exposing', methods=['GET', 'PUT'])
def shutter_exposing():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'shutter' not in request_dict:
            return object_not_found('shutter')
        sh_dict = request_dict['shutter']
        if not isinstance(sh_dict, dict):
            return is_not_object('shutter')
        if 'exposing' not in sh_dict:
            return bool_not_found('exposing')
        exposing = sh_dict['exposing']
        if not isinstance(exposing, bool):
            return is_not_bool('exposing')
        if exposing:
            return bad_bool_value('exposing', False, exposing)
        else:
            shutter.stop_exposure()
    shutter_exposing_dict['timestamp'] = get_timestamp()
    shutter_exposing_dict['shutter']['exposing'] = shutter.get_exposing()
    return shutter_exposing_dict


shutter_homing_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'shutter': {
        'homing': True
    }
}


shutter_homing_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'shutter is currently in motion',
    'shutter': {
        'homing': True
    }
}


@app.route('/shutter/homing', methods=['GET', 'PUT'])
def shutter_homing():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'shutter' not in request_dict:
            return object_not_found('shutter')
        sh_dict = request_dict['shutter']
        if not isinstance(sh_dict, dict):
            return is_not_object('shutter')
        if 'homing' not in sh_dict:
            return bool_not_found('homing')
        homing = sh_dict['homing']
        if not isinstance(homing, bool):
            return is_not_bool('homing')
        if homing:
            homing, errmsg = shutter.home()
            if not homing:
                shutter_homing_error_dict['timestamp'] = get_timestamp()
                shutter_homing_error_dict['errmsg'] = errmsg
                shutter_homing_error_dict['shutter']['homing'] = shutter.get_homing()
                return resource_conflict(shutter_homing_error_dict)
        elif not shutter.stop():
            shutter_homing_error_dict['timestamp'] = get_timestamp()
            shutter_homing_error_dict['errmsg'] = 'exposure in progress'
            shutter_homing_error_dict['shutter']['homing'] = False
            return resource_conflict(shutter_homing_error_dict)
    shutter_homing_dict['timestamp'] = get_timestamp()
    shutter_homing_dict['shutter']['homing'] = shutter.get_homing()
    return shutter_homing_dict


shutter_moving_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'shutter': {
        'moving': True
    }
}


shutter_moving_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'shutter is currently in motion',
    'shutter': {
        'moving': True
    }
}


@app.route('/shutter/moving', methods=['GET', 'PUT'])
def shutter_moving():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'shutter' not in request_dict:
            return object_not_found('shutter')
        sh_dict = request_dict['shutter']
        if not isinstance(sh_dict, dict):
            return is_not_object('shutter')
        if 'moving' not in sh_dict:
            return bool_not_found('moving')
        moving = sh_dict['moving']
        if not isinstance(moving, bool):
            return is_not_bool('moving')
        if moving:
            return bad_bool_value('moving', False, moving)
        elif not shutter.stop():
            shutter_moving_error_dict['timestamp'] = get_timestamp()
            shutter_moving_error_dict['errmsg'] = 'exposure in progress'
            shutter_moving_error_dict['shutter']['moving'] = False
            return resource_conflict(shutter_moving_error_dict)
    shutter_moving_dict['timestamp'] = get_timestamp()
    shutter_moving_dict['shutter']['moving'] = shutter.get_moving()
    return shutter_moving_dict


shutter_position_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'shutter': {
        'position': 999.0
    }
}

shutter_position_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'shutter is currently in motion',
    'shutter': {
        'position': 999.0
    }
}


@app.route('/shutter/position', methods=['GET', 'PUT'])
def shutter_position():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'shutter' not in request_dict:
            return object_not_found('shutter')
        sh_dict = request_dict['shutter']
        if not isinstance(sh_dict, dict):
            return is_not_object('shutter')
        if 'position' not in sh_dict:
            return float_not_found('position')
        position = sh_dict['position']
        if isinstance(position, int):
            position = float(position)
        if not isinstance(position, float):
            return is_not_float('position')
        if position < -360.0 or position > 360.0:
            return float_out_of_range('position', position, -360.0, 360.0)
        changing, errmsg = shutter.change_position(position)
        if not changing:
            shutter_position_error_dict['timestamp'] = get_timestamp()
            shutter_position_error_dict['errmsg'] = errmsg
            shutter_position_error_dict['shutter']['position'] = shutter.get_position()
            return resource_conflict(shutter_position_error_dict)
    shutter_position_dict['timestamp'] = get_timestamp()
    shutter_position_dict['shutter']['position'] = shutter.get_position()
    return shutter_position_dict


shutter_exposure_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'shutter': {
        'exposure': {
            'duration': 0.0,
            'light': False,
            'utstart': 0.0,
            'utstop': 0.0,
            'clock_error': 0.0
        }
    }
}


shutter_exposure_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'shutter error',
    'shutter': {
        'exposure': {
            'duration': 0.0,
            'light': False,
            'utstart': 0.0,
            'utstop': 0.0,
            'clock_error': 0.0
        }
    }
}


@app.route('/shutter/exposure', methods=['GET', 'PUT'])
def shutter_exposure():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'shutter' not in request_dict:
            return object_not_found('shutter')
        sh_dict = request_dict['shutter']
        if not isinstance(sh_dict, dict):
            return is_not_object('shutter')
        if 'exposure' not in sh_dict:
            return object_not_found('exposure')
        sh_dict = sh_dict['exposure']
        if not isinstance(sh_dict, dict):
            return is_not_object('exposure')
        if 'duration' not in sh_dict:
            return float_not_found('duration')
        duration = sh_dict['duration']
        if isinstance(duration, int):
            duration = float(duration)
        if not isinstance(duration, float):
            return is_not_float('duration')
        if duration < 0.0 or duration > SHUTTER_MAX_EXPOSURE_SECS:
            return float_out_of_range('duration', duration, 0.0, SHUTTER_MAX_EXPOSURE_SECS)
        if 'light' not in sh_dict:
            return bool_not_found('light')
        light = sh_dict['light']
        if not isinstance(light, bool):
            return is_not_bool('light')
        for fw in filterwheels:
            if fw.get_position() == 808:
                shutter_exposure_error_dict['timestamp'] = get_timestamp()
                shutter_exposure_error_dict['errmsg'] = 'filterwheel is currently in motion'
                return resource_conflict(shutter_exposure_error_dict)
        exposing, errmsg = shutter.expose(duration, light)
        if not exposing:
            shutter_exposure_error_dict['timestamp'] = get_timestamp()
            shutter_exposure_error_dict['errmsg'] = errmsg
            return resource_conflict(shutter_exposure_error_dict)
    shutter_exposure_dict['timestamp'] = get_timestamp()
    duration, light, utstart, utstop, clock_error = shutter.get_exposure()
    sh_dict = shutter_exposure_dict['shutter']['exposure']
    sh_dict['duration'] = duration
    sh_dict['light'] = light
    sh_dict['utstart'] = utstart
    sh_dict['utstop'] = utstop
    sh_dict['clock_error'] = clock_error
    return shutter_exposure_dict


status_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'name': 'fw1m0',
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
        'filterwheels',
        'shutter'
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

if 'unittest' not in sys.modules.keys():
    shutter.home()

if __name__ == '__main__':
    app.run(host='0.0.0.0')
