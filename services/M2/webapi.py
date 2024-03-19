from datetime import datetime, timezone
from http import HTTPStatus
import logging
import os
import sys
import time

from flask import Flask, request, Response, abort, jsonify
from PY_Motion.main import PMDAxisInterface
from fpga import FPGAInterface
from m2 import M2, M2_TILT_LIMIT
from pole import POLE_LENGTH_MM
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

m2 = M2.get_m2(pmd, fpga)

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


m2_status_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'm2': {
        'focus': 999.0,
        'pitch': 99999.0,
        'roll': 99999.0,
        'pole': {
            'position': 999.0,
            'negative_limit': True,
            'positive_limit': True
        },
        'pole_left': {
            'position': 999.0,
            'negative_limit': True,
            'positive_limit': True
        },
        'pole_right': {
            'position': 999.0,
            'negative_limit': True,
            'positive_limit': True
        },
        'moving': False,
        'homed': False,
        'ir1_degc': 0.0,
        'ir2_degc': 0.0,
        'ir3_degc': 0.0,
        'board_degc': 0.0,
        'ota_truss_node_degc': 0.0,
        'ota_mid_truss_degc': 0.0,
        'fan_level': 0.0,
        'fan_rpm': 0
    }
}


@app.route('/m2/status', methods=['GET'])
def get_m2_status():
    m2_status_dict['timestamp'] = get_timestamp()
    stats = m2.get_legacy_stats()
    m2_dict = m2_status_dict['m2']
    m2_dict['focus'] = stats.focus
    m2_dict['pitch'] = stats.pitch
    m2_dict['roll'] = stats.roll
    pole_dict = m2_dict['pole']
    pole_dict['position'] = stats.pole.position
    pole_dict['negative_limit'] = stats.pole.negative_limit
    pole_dict['positive_limit'] = stats.pole.positive_limit
    pole_dict = m2_dict['pole_left']
    pole_dict['position'] = stats.pole_left.position
    pole_dict['negative_limit'] = stats.pole_left.negative_limit
    pole_dict['positive_limit'] = stats.pole_left.positive_limit
    pole_dict = m2_dict['pole_right']
    pole_dict['position'] = stats.pole_right.position
    pole_dict['negative_limit'] = stats.pole_right.negative_limit
    pole_dict['positive_limit'] = stats.pole_right.positive_limit
    m2_dict['moving'] = stats.moving
    m2_dict['homed'] = m2.get_homed()
    ir1_degc, ir2_degc, ir3_degc, board_degc, ota_truss_node_degc, ota_mid_truss_degc = m2.get_temperatures()
    m2_dict['ir1_degc'] = ir1_degc
    m2_dict['ir2_degc'] = ir2_degc
    m2_dict['ir3_degc'] = ir3_degc
    m2_dict['board_degc'] = board_degc
    m2_dict['ota_truss_node_degc'] = ota_truss_node_degc
    m2_dict['ota_mid_truss_degc'] = ota_mid_truss_degc
    m2_dict['fan_level'] = m2.get_fan_level()
    m2_dict['fan_rpm'] = m2.get_fan_rpm()
    return m2_status_dict


m2_position_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'm2': {
        'focus': 999.0,
        'pitch': 99999.0,
        'roll': 99999.0,
        'negative_limit': True,
        'positive_limit': True
    }
}


@app.route('/m2/position', methods=['GET'])
def get_m2_position():
    m2_position_dict['timestamp'] = get_timestamp()
    m2_dict = m2_position_dict['m2']
    focus, pitch, roll, negative_limit, positive_limit = m2.get_position()
    m2_dict['focus'] = focus
    m2_dict['pitch'] = pitch
    m2_dict['roll'] = roll
    m2_dict['negative_limit'] = negative_limit
    m2_dict['positive_limit'] = positive_limit
    return m2_position_dict


m2_homed_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'm2': {
        'homed': False
    }
}


m2_homed_busy_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'M2 stage is currently in motion',
    'm2': {
        'homed': False
    }
}


@app.route('/m2/homed', methods=['GET', 'PUT'])
def m2_homed():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'm2' not in request_dict:
            return object_not_found('m2')
        m2_dict = request_dict['m2']
        if not isinstance(m2_dict, dict):
            return is_not_object('m2')
        if 'homed' not in m2_dict:
            return bool_not_found('homed')
        homed = m2_dict['homed']
        if not isinstance(homed, bool):
            return is_not_bool('homed')
        if homed:
            if not m2.home():
                m2_homed_busy_dict['timestamp'] = get_timestamp()
                return resource_conflict(m2_homed_busy_dict)
        else:
            return bad_bool_value('homed', True, homed)
    m2_homed_dict['timestamp'] = get_timestamp()
    m2_homed_dict['m2']['homed'] = m2.get_homed()
    return m2_homed_dict


m2_moving_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'm2': {
        'moving': True
    }
}


@app.route('/m2/moving', methods=['GET', 'PUT'])
def m2_moving():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'm2' not in request_dict:
            return object_not_found('m2')
        m2_dict = request_dict['m2']
        if not isinstance(m2_dict, dict):
            return is_not_object('m2')
        if 'moving' not in m2_dict:
            return bool_not_found('moving')
        moving = m2_dict['moving']
        if not isinstance(moving, bool):
            return is_not_bool('moving')
        if moving:
            return bad_bool_value('moving', False, moving)
        else:
            m2.stop()
    m2_moving_dict['timestamp'] = get_timestamp()
    m2_moving_dict['m2']['moving'] = m2.get_moving()
    return m2_moving_dict


m2_focus_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'm2': {
        'focus': 999.0
    }
}

m2_focus_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'M2 stage is currently in motion',
    'm2': {
        'focus': 999.0
    }
}


@app.route('/m2/focus', methods=['GET', 'PUT'])
def m2_focus():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'm2' not in request_dict:
            return object_not_found('m2')
        m2_dict = request_dict['m2']
        if not isinstance(m2_dict, dict):
            return is_not_object('m2')
        if 'focus' not in m2_dict:
            return float_not_found('focus')
        focus = m2_dict['focus']
        if isinstance(focus, int):
            focus = float(focus)
        if not isinstance(focus, float):
            return is_not_float('focus')
        if focus < -POLE_LENGTH_MM or focus > POLE_LENGTH_MM:
            return float_out_of_range('focus', focus, -POLE_LENGTH_MM, POLE_LENGTH_MM)
        changing, errmsg = m2.change_focus(focus)
        if not changing:
            m2_focus_error_dict['timestamp'] = get_timestamp()
            m2_focus_error_dict['errmsg'] = errmsg
            m2_focus_error_dict['m2']['focus'] = m2.get_focus()
            return resource_conflict(m2_focus_error_dict)
    m2_focus_dict['timestamp'] = get_timestamp()
    m2_focus_dict['m2']['focus'] = m2.get_focus()
    return m2_focus_dict


m2_pitch_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'm2': {
        'pitch': 99999.0
    }
}

m2_pitch_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'M2 stage is currently in motion',
    'm2': {
        'pitch': 99999.0
    }
}


@app.route('/m2/pitch', methods=['GET', 'PUT'])
def m2_pitch():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'm2' not in request_dict:
            return object_not_found('m2')
        m2_dict = request_dict['m2']
        if not isinstance(m2_dict, dict):
            return is_not_object('m2')
        if 'pitch' not in m2_dict:
            return float_not_found('pitch')
        pitch = m2_dict['pitch']
        if isinstance(pitch, int):
            pitch = float(pitch)
        if not isinstance(pitch, float):
            return is_not_float('pitch')
        if pitch < -M2_TILT_LIMIT or pitch > M2_TILT_LIMIT:
            return float_out_of_range('pitch', pitch, -M2_TILT_LIMIT, M2_TILT_LIMIT)
        changing, errmsg = m2.change_pitch(pitch)
        if not changing:
            m2_pitch_error_dict['timestamp'] = get_timestamp()
            m2_pitch_error_dict['errmsg'] = errmsg
            m2_pitch_error_dict['m2']['pitch'] = m2.get_pitch()
            return resource_conflict(m2_pitch_error_dict)
    m2_pitch_dict['timestamp'] = get_timestamp()
    m2_pitch_dict['m2']['pitch'] = m2.get_pitch()
    return m2_pitch_dict


m2_roll_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'm2': {
        'roll': 99999.0
    }
}

m2_roll_error_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'M2 stage is currently in motion',
    'm2': {
        'roll': 99999.0
    }
}


@app.route('/m2/roll', methods=['GET', 'PUT'])
def m2_roll():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'm2' not in request_dict:
            return object_not_found('m2')
        m2_dict = request_dict['m2']
        if not isinstance(m2_dict, dict):
            return is_not_object('m2')
        if 'roll' not in m2_dict:
            return float_not_found('roll')
        roll = m2_dict['roll']
        if isinstance(roll, int):
            roll = float(roll)
        if not isinstance(roll, float):
            return is_not_float('roll')
        if roll < -M2_TILT_LIMIT or roll > M2_TILT_LIMIT:
            return float_out_of_range('roll', roll, -M2_TILT_LIMIT, M2_TILT_LIMIT)
        changing, errmsg = m2.change_roll(roll)
        if not changing:
            m2_roll_error_dict['timestamp'] = get_timestamp()
            m2_roll_error_dict['errmsg'] = errmsg
            m2_roll_error_dict['m2']['roll'] = m2.get_roll()
            return resource_conflict(m2_roll_error_dict)
    m2_roll_dict['timestamp'] = get_timestamp()
    m2_roll_dict['m2']['roll'] = m2.get_roll()
    return m2_roll_dict


m2_temps_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'm2': {
        'ir1_degc': 0.0,
        'ir2_degc': 0.0,
        'ir3_degc': 0.0,
        'board_degc': 0.0,
        'ota_truss_node_degc': 0.0,
        'ota_mid_truss_degc': 0.0
    }
}


@app.route('/m2/temperatures', methods=['GET'])
def get_m2_temperatures():
    m2_temps_dict['timestamp'] = get_timestamp()
    m2_dict = m2_temps_dict['m2']
    ir1_degc, ir2_degc, ir3_degc, board_degc, ota_truss_node_degc, ota_mid_truss_degc = m2.get_temperatures()
    m2_dict['ir1_degc'] = ir1_degc
    m2_dict['ir2_degc'] = ir2_degc
    m2_dict['ir3_degc'] = ir3_degc
    m2_dict['board_degc'] = board_degc
    m2_dict['ota_truss_node_degc'] = ota_truss_node_degc
    m2_dict['ota_mid_truss_degc'] = ota_mid_truss_degc
    return m2_temps_dict


m2_fan_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'm2': {
        'fan_level': 0.0,
        'fan_rpm': 0
    }
}


@app.route('/m2/fan', methods=['GET', 'PUT'])
def m2_fan():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'm2' not in request_dict:
            return object_not_found('m2')
        m2_dict = request_dict['m2']
        if not isinstance(m2_dict, dict):
            return is_not_object('m2')
        if 'fan_level' not in m2_dict:
            return float_not_found('fan_level')
        fan_level = m2_dict['fan_level']
        if isinstance(fan_level, int):
            fan_level = float(fan_level)
        if not isinstance(fan_level, float):
            return is_not_float('fan_level')
        if fan_level < 0.0 or fan_level > 1.0:
            return float_out_of_range('fan_level', fan_level, 0.0, 1.0)
        m2.set_fan_level(fan_level)
    m2_fan_dict['timestamp'] = get_timestamp()
    m2_dict = m2_fan_dict['m2']
    m2_dict['fan_level'] = m2.get_fan_level()
    m2_dict['fan_rpm'] = m2.get_fan_rpm()
    return m2_fan_dict


@app.route('/m2/config', methods=['GET'])
def get_m2_config():
    m2_config_dict = m2.get_config()
    m2_config_dict['timestamp'] = get_timestamp()
    return m2_config_dict


status_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'name': 'ots',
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
        'm2'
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

#if 'unittest' not in sys.modules.keys():
#    m2.home()

if __name__ == '__main__':
    app.run(host='0.0.0.0')
