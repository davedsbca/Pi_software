from datetime import datetime, timezone
from http import HTTPStatus
import logging
import os
import sys
import time

from flask import Flask, request, Response, abort, jsonify
from PY_Motion.main import PMDAxisInterface
from aguwheel import AGUWheel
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

aguwheel = AGUWheel.get_wheel(pmd, fpga)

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


def is_not_object(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not an object")


def is_not_integer(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not an integer")


def is_not_bool(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not a bool")


def integer_out_of_range(key: str, received: int, range_lo: int, range_hi: int) -> Response:
    return bad_request(f"JSON '{key}': value {received} out of range {range_lo} - {range_hi}")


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


aguwheel_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'aguwheel': {
        'homing': True,
        'position': -1
    }
}


@app.route('/aguwheel', methods=['GET'])
def get_aguwheel():
    aguwheel_dict['timestamp'] = get_timestamp()
    position = aguwheel.get_position()
    fw_dict = aguwheel_dict['aguwheel']
    fw_dict['homing'] = position == 808
    fw_dict['position'] = position
    return aguwheel_dict


aguwheel_homing_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'aguwheel': {
        'homing': True
    }
}

aguwheel_homing_busy_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'wheel is currently in motion',
    'aguwheel': {
        'homing': True
    }
}


@app.route('/aguwheel/homing', methods=['GET', 'PUT'])
def aguwheel_homing():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'aguwheel' not in request_dict:
            return object_not_found('aguwheel')
        fw_dict = request_dict['aguwheel']
        if not isinstance(fw_dict, dict):
            return is_not_object('aguwheel')
        if 'homing' not in fw_dict:
            return bool_not_found('homing')
        homing = fw_dict['homing']
        if not isinstance(homing, bool):
            return is_not_bool('homing')
        if homing:
            if not aguwheel.home():
                aguwheel_homing_busy_dict['timestamp'] = get_timestamp()
                return resource_conflict(aguwheel_homing_busy_dict)
        else:
            aguwheel.stop()
    aguwheel_homing_dict['timestamp'] = get_timestamp()
    fw_dict = aguwheel_homing_dict['aguwheel']
    fw_dict['homing'] = aguwheel.get_position() == 808
    return aguwheel_homing_dict


aguwheel_position_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'aguwheel': {
        'position': -1
    }
}

aguwheel_position_busy_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'errmsg': 'wheel is currently in motion',
    'aguwheel': {
        'position': 808
    }
}


@app.route('/aguwheel/position', methods=['GET', 'PUT'])
def aguwheel_position():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'aguwheel' not in request_dict:
            return object_not_found('aguwheel')
        fw_dict = request_dict['aguwheel']
        if not isinstance(fw_dict, dict):
            return is_not_object('aguwheel')
        if 'position' not in fw_dict:
            return integer_not_found('position')
        position = fw_dict['position']
        if not isinstance(position, int):
            return is_not_integer('position')
        if position < -1 or position >= aguwheel.wheel_positions:
            return integer_out_of_range('position', position, -1, aguwheel.wheel_positions - 1)
        if position >= 0:
            if not aguwheel.change_position(position):
                aguwheel_position_busy_dict['timestamp'] = get_timestamp()
                return resource_conflict(aguwheel_position_busy_dict)
        else:
            aguwheel.stop()
    aguwheel_position_dict['timestamp'] = get_timestamp()
    fw_dict = aguwheel_position_dict['aguwheel']
    fw_dict['position'] = aguwheel.get_position()
    return aguwheel_position_dict


aguwheel_config_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'aguwheel': {
        'positions': 5,
        'motor_drive_current': 0.0,
        'ignore_detent_sensor': False
    }
}


@app.route('/aguwheel/config', methods=['GET'])
def get_aguwheel_config():
    aguwheel_config_dict['timestamp'] = get_timestamp()
    motor_drive_current, ignore_detent_sensor = aguwheel.get_config()
    fw_dict = aguwheel_config_dict['aguwheel']
    fw_dict['motor_drive_current'] = motor_drive_current
    fw_dict['ignore_detent_sensor'] = ignore_detent_sensor
    return aguwheel_config_dict


status_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'name': 'nres-agu',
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
        'aguwheel'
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
