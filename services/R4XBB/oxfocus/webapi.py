from datetime import datetime, timezone
from http import HTTPStatus
import logging
import os
import sys
import time

from flask import Flask, request, Response, abort, jsonify
from PY_Motion.main import PMDAxisInterface
from filterwheel import Filterwheel
from focus import Focus, FOCUS_STAGE_LENGTH_MM
from fpga import FPGAInterface
from system import System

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

focus = Focus.get_focus(pmd)
filterwheel = Filterwheel.get_filterwheels(pmd, fpga)[0]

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


focus_status_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'focus': {
        'position': 0.0,
        'homing': True,
        'moving': True,
        'negative_limit': True,
        'positive_limit': True
    }
}


@app.route('/focus', methods=['GET'])
def get_focus():
    focus_status_dict['timestamp'] = get_timestamp()
    position, homing, moving, at_negative_limit, at_positive_limit = focus.get_status()
    focus_dict = focus_status_dict['focus']
    focus_dict['position'] = position
    focus_dict['homing'] = homing
    focus_dict['moving'] = moving
    focus_dict['negative_limit'] = at_negative_limit
    focus_dict['positive_limit'] = at_positive_limit
    return focus_status_dict


focus_config_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'focus': {
        'motor_drive_current': 0.0,
        'mechanical_zero_offset': 0.0,
        'encoder_disabled': False
    }
}


@app.route('/focus/config', methods=['GET'])
def get_focus_config():
    focus_config_dict['timestamp'] = get_timestamp()
    motor_drive_current, mechanical_zero_offset, encoder_disabled = focus.get_config()
    focus_dict = focus_config_dict['focus']
    focus_dict['motor_drive_current'] = motor_drive_current
    focus_dict['mechanical_zero_offset'] = mechanical_zero_offset
    focus_dict['encoder_disabled'] = encoder_disabled
    return focus_config_dict


focus_homing_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'focus': {
        'homing': True
    }
}


focus_homing_busy_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'focus stage is currently in motion',
    'focus': {
        'homing': True
    }
}


@app.route('/focus/homing', methods=['GET', 'PUT'])
def get_focus_homing():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'focus' not in request_dict:
            return object_not_found('focus')
        focus_dict = request_dict['focus']
        if not isinstance(focus_dict, dict):
            return is_not_object('focus')
        if 'homing' not in focus_dict:
            return bool_not_found('homing')
        homing = focus_dict['homing']
        if not isinstance(homing, bool):
            return is_not_bool('homing')
        if homing:
            if not focus.home():
                focus_homing_busy_dict['timestamp'] = get_timestamp()
                return resource_conflict(focus_homing_busy_dict)
        else:
            focus.stop()
    focus_homing_dict['timestamp'] = get_timestamp()
    focus_homing_dict['focus']['homing'] = focus.get_homing()
    return focus_homing_dict


focus_moving_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'focus': {
        'moving': True
    }
}


@app.route('/focus/moving', methods=['GET', 'PUT'])
def get_focus_moving():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'focus' not in request_dict:
            return object_not_found('focus')
        focus_dict = request_dict['focus']
        if not isinstance(focus_dict, dict):
            return is_not_object('focus')
        if 'moving' not in focus_dict:
            return bool_not_found('moving')
        moving = focus_dict['moving']
        if not isinstance(moving, bool):
            return is_not_bool('moving')
        if moving:
            return bad_bool_value('moving', False, moving)
        else:
            focus.stop()
    focus_moving_dict['timestamp'] = get_timestamp()
    focus_moving_dict['focus']['moving'] = focus.get_moving()
    return focus_moving_dict


focus_position_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'focus': {
        'position': 999.0
    }
}

focus_position_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'focus stage is currently in motion',
    'focus': {
        'position': 999.0
    }
}


@app.route('/focus/position', methods=['GET', 'PUT'])
def focus_position():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'focus' not in request_dict:
            return object_not_found('focus')
        focus_dict = request_dict['focus']
        if not isinstance(focus_dict, dict):
            return is_not_object('focus')
        if 'position' not in focus_dict:
            return float_not_found('position')
        position = focus_dict['position']
        if isinstance(position, int):
            position = float(position)
        if not isinstance(position, float):
            return is_not_float('position')
        if position < -FOCUS_STAGE_LENGTH_MM or position > FOCUS_STAGE_LENGTH_MM:
            return float_out_of_range('position', position, -FOCUS_STAGE_LENGTH_MM, FOCUS_STAGE_LENGTH_MM)
        changing, errmsg = focus.change_position(position)
        if not changing:
            focus_position_error_dict['timestamp'] = get_timestamp()
            focus_position_error_dict['errmsg'] = errmsg
            focus_position_error_dict['focus']['position'] = focus.get_position()
            return resource_conflict(focus_position_error_dict)
    focus_position_dict['timestamp'] = get_timestamp()
    focus_position_dict['focus']['position'] = focus.get_position()
    return focus_position_dict


filterwheel_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheel': {
        'id': 0,
        'type': {
            'positions': 10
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
    if fw_id != 0:
        abort(404)
    filterwheel_dict['timestamp'] = get_timestamp()
    position, temperature, humidity = filterwheel.get_status()
    fw_dict = filterwheel_dict['filterwheel']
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
            'positions': 10
        }
    }
}


@app.route('/filterwheel/<int:fw_id>/type', methods=['GET'])
def get_filterwheel_type(fw_id: int):
    if fw_id != 0:
        abort(404)
    filterwheel_type_dict['timestamp'] = get_timestamp()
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
    if fw_id != 0:
        abort(404)
    fw = filterwheel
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
                return resource_conflict(filterwheel_homing_busy_dict)
        else:
            fw.stop()
    filterwheel_homing_dict['timestamp'] = get_timestamp()
    fw_dict = filterwheel_homing_dict['filterwheel']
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
    if fw_id != 0:
        abort(404)
    fw = filterwheel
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
        if position >= 0:
            if not fw.change_position(position):
                filterwheel_position_busy_dict['timestamp'] = get_timestamp()
                return resource_conflict(filterwheel_position_busy_dict)
        else:
            fw.stop()
    filterwheel_position_dict['timestamp'] = get_timestamp()
    fw_dict = filterwheel_position_dict['filterwheel']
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
    if fw_id != 0:
        abort(404)
    filterwheel_environ_dict['timestamp'] = get_timestamp()
    temperature, humidity = filterwheel.get_environment()
    fw_dict = filterwheel_environ_dict['filterwheel']['environment']
    fw_dict['temperature'] = temperature
    fw_dict['humidity'] = humidity
    return filterwheel_environ_dict


filterwheel_config_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheel': {
        'id': 0,
        'motor_drive_current': 0.0,
        'ignore_detent_sensor': False
    }
}


@app.route('/filterwheel/<int:fw_id>/config', methods=['GET'])
def get_filterwheel_config(fw_id: int):
    if fw_id != 0:
        abort(404)
    filterwheel_config_dict['timestamp'] = get_timestamp()
    motor_drive_current, ignore_detent_sensor = filterwheel.get_config()
    fw_dict = filterwheel_config_dict['filterwheel']
    fw_dict['motor_drive_current'] = motor_drive_current
    fw_dict['ignore_detent_sensor'] = ignore_detent_sensor
    return filterwheel_config_dict


all_filterwheels_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': [
         {'filterwheel': {
            'id': 0,
            'type': {
                'positions': 10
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
    all_filterwheels_dict['timestamp'] = get_timestamp()
    position, temperature, humidity = filterwheel.get_status()
    fw_dict = all_filterwheels_dict['filterwheels'][0]['filterwheel']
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
                'positions': 10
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
        }}
    ]
}

all_filterwheels_homing_busy_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'filterwheel is currently in motion',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'homing': True
        }}
    ]
}


@app.route('/filterwheels/homing', methods=['GET', 'PUT'])
def all_filterwheels_homing():
    fw = filterwheel
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'filterwheels' not in request_dict:
            return object_not_found('filterwheels')
        fw_list = request_dict['filterwheels']
        if not isinstance(fw_list, list):
            return is_not_array('filterwheels')
        fw_count = len(fw_list)
        if fw_count != 1:
            return bad_array_length('filterwheels', 1, fw_count)
        fw_dict = fw_list[0]['filterwheel']
        if not isinstance(fw_dict, dict):
            return is_not_object('filterwheel')
        if 'id' not in fw_dict:
            return integer_not_found('id')
        fw_id = fw_dict['id']
        if not isinstance(fw_id, int):
            return is_not_integer('id')
        if fw_id != 0:
            return bad_integer_value('id', 0, fw_id)
        homing = fw_dict['homing']
        if not isinstance(homing, bool):
            return is_not_bool('homing')
        if homing:
            if not fw.home():
                all_filterwheels_homing_busy_dict['timestamp'] = get_timestamp()
                return resource_conflict(all_filterwheels_homing_busy_dict)
        else:
            fw.stop()
    fw_dict = all_filterwheels_homing_dict['filterwheels'][0]['filterwheel']
    all_filterwheels_homing_dict['timestamp'] = get_timestamp()
    fw_dict['homing'] = fw.get_position() == 808
    return all_filterwheels_homing_dict


all_filterwheel_positions_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'position': -1
        }}
    ]
}

all_filterwheel_positions_busy_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'filterwheel is currently in motion',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'position': 808
        }}        
    ]
}


@app.route('/filterwheels/position', methods=['GET', 'PUT'])
def all_filterwheel_positions():
    fw = filterwheel
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'filterwheels' not in request_dict:
            return object_not_found('filterwheels')
        fw_list = request_dict['filterwheels']
        if not isinstance(fw_list, list):
            return is_not_array('filterwheels')
        fw_count = len(fw_list)
        if fw_count != 1:
            return bad_array_length('filterwheels', 1, fw_count)
        fw_dict = fw_list[0]['filterwheel']
        if not isinstance(fw_dict, dict):
            return is_not_object('filterwheel')
        if 'id' not in fw_dict:
            return integer_not_found('id')
        fw_id = fw_dict['id']
        if not isinstance(fw_id, int):
            return is_not_integer('id')
        if fw_id != 0:
            return bad_integer_value('id', 0, fw_id)
        if 'position' not in fw_dict:
            return integer_not_found('position')
        position = fw_dict['position']
        if not isinstance(position, int):
            return is_not_integer('position')
        if position < -1 or position >= fw.filter_positions:
            return integer_out_of_range('position', position, -1, fw.filter_positions - 1)
        if position >= 0:
            if not fw.change_position(position):
                all_filterwheel_positions_busy_dict['timestamp'] = get_timestamp()
                return resource_conflict(all_filterwheel_positions_busy_dict)
        else:
            fw.stop()
    fw_dict = all_filterwheel_positions_dict['filterwheels'][0]['filterwheel']
    all_filterwheel_positions_dict['timestamp'] = get_timestamp()
    fw_dict['position'] = fw.get_position()
    return all_filterwheel_positions_dict


all_filterwheel_environs_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'environment': {
                'temperature': 0.0,
                'humidity': 0.0,
        }}}
    ]
}


@app.route('/filterwheels/environment', methods=['GET'])
def get_all_filterwheel_environs():
    fw_dict = all_filterwheel_environs_dict['filterwheels'][0]['filterwheel']['environment']
    all_filterwheel_environs_dict['timestamp'] = get_timestamp()
    temperature, humidity = filterwheel.get_environment()
    fw_dict['temperature'] = temperature
    fw_dict['humidity'] = humidity
    return all_filterwheel_environs_dict


all_filterwheel_configs_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'filterwheels': [
        {'filterwheel': {
            'id': 0,
            'motor_drive_current': 0.0,
            'ignore_detent_sensor': False
        }}
    ]
}


@app.route('/filterwheels/config', methods=['GET'])
def get_all_filterwheel_configs():
    fw_dict = all_filterwheel_configs_dict['filterwheels'][0]['filterwheel']
    all_filterwheel_configs_dict['timestamp'] = get_timestamp()
    motor_drive_current, ignore_detent_sensor = filterwheel.get_config()
    fw_dict['motor_drive_current'] = motor_drive_current
    fw_dict['ignore_detent_sensor'] = ignore_detent_sensor
    return all_filterwheel_configs_dict


status_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'name': 'oxfocus',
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
        'focus'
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
    focus.home()

if __name__ == '__main__':
    app.run(host='0.0.0.0')
