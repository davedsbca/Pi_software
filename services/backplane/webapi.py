from datetime import datetime, timezone
from http import HTTPStatus
import logging
import os
from pathlib import Path
import sys
import time

from flask import Flask, request, Response, abort, jsonify, redirect
from werkzeug.utils import secure_filename
from backplane import Backplane, EEPROM_SIZE_BYTES, EEPROM_FILENAME_BLOCK_SIZE_BYTES
from system import System
from version import BACKPLANE_SOFTWARE_VERSION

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

backplane = Backplane.get_backplane()

system = System.get_system()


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


def is_not_object(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not an object")


def is_not_integer(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not an integer")


def is_not_bool(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not a bool")


def is_not_float(key: str) -> Response:
    return bad_request(f"JSON value '{key}' is not a float")


def bad_integer_value(key: str, expected: int, received: int) -> Response:
    return bad_request(f"JSON '{key}': expected {expected}, received {received}")


def float_out_of_range(key: str, received: float, range_lo: float, range_hi: float) -> Response:
    return bad_request(f"JSON '{key}': value {received} out of range {range_lo} - {range_hi}")


@app.before_request
def log_request():
    msg = f'{request.headers.get("X-Forwarded-For", request.remote_addr)} {request.method} {request.url}'
    if request.method == 'PUT':
        log.info(msg)
        if request.is_json:
            log.info(request.data)
    else:
        log.debug(msg)


backplane_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'backplane': {
        'version': BACKPLANE_SOFTWARE_VERSION,
        'sisn': 'not found',
        'name': 'Unknown Instrument Crate',
        'size': 'unknown',
        'inletTemp': -273.15,
        'outletTemp': -273.15,
        'fanEnabled': False,
        'fanError': True,
        'fanRunning': False,
        'fanLevel': 0.0,
        'slots': [
            {'slot': {
                'id': 1,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }},
            {'slot': {
                'id': 2,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }},
            {'slot': {
                'id': 3,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }},
            {'slot': {
                'id': 4,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }},
            {'slot': {
                'id': 5,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }},
            {'slot': {
                'id': 6,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }},
            {'slot': {
                'id': 7,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }},
            {'slot': {
                'id': 8,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }},
            {'slot': {
                'id': 9,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }},
            {'slot': {
                'id': 10,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }},
            {'slot': {
                'id': 11,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }},
            {'slot': {
                'id': 12,
                'occupied': False,
                'power': False,
                'current': 0.0,
                'name': 'N/A',
                'sisn': 'not found',
            }}
        ]
    }
}


@app.route('/backplane', methods=['GET'])
def get_backplane():
    backplane_dict['timestamp'] = get_timestamp()
    bp_dict = backplane_dict['backplane']
    bp_dict['sisn'] = backplane.get_sisn()
    bp_dict['name'] = backplane.get_name()
    bp_dict['size'] = backplane.get_size()
    inlet_temp, outlet_temp = backplane.get_temperatures()
    bp_dict['inletTemp'] = inlet_temp
    bp_dict['outletTemp'] = outlet_temp
    level, running = backplane.get_legacy_fan_stats()
    bp_dict['fanEnabled'] = level != 0.0
    bp_dict['fanError'] = level != 0.0 and not running
    bp_dict['fanRunning'] = running
    bp_dict['fanLevel'] = level
    occupied_slots = backplane.get_occupied_slots()
    for slot in range(1, 13):
        slot_dict = bp_dict['slots'][slot - 1]['slot']
        slot_dict['occupied'] = slot in occupied_slots
        power, current = backplane.get_power_current(slot)
        slot_dict['power'] = power
        slot_dict['current'] = current
        slot_dict['name'] = backplane.get_name(slot)
        slot_dict['sisn'] = backplane.get_sisn(slot)
    return backplane_dict


backplane_status_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'backplane': {
        'type': 'unknown',
        'assembly': '',
        'size': 'unknown',
        'sisn': 'not found',
        'programmed': '',
        'comment': '',
        'inlet_degc': -273.15,
        'outlet_degc': -273.15,
        'fan_volts': 0,
        'fan_level': 0.0,
        'fan_rpm': 0
    }
}


@app.route('/backplane/status', methods=['GET'])
def get_backplane_status():
    backplane_status_dict['timestamp'] = get_timestamp()
    bp_dict = backplane_status_dict['backplane']
    bp_dict['type'] = backplane.get_name()
    assembly, programmed, comment = backplane.get_info()
    bp_dict['assembly'] = assembly
    bp_dict['size'] = backplane.get_size()
    bp_dict['sisn'] = backplane.get_sisn()
    bp_dict['programmed'] = programmed
    bp_dict['comment'] = comment
    inlet, outlet = backplane.get_temperatures()
    bp_dict['inlet_degc'] = inlet
    bp_dict['outlet_degc'] = outlet
    bp_dict['fan_volts'] = backplane.get_fan_volts()
    bp_dict['fan_level'] = backplane.get_fan_level()
    bp_dict['fan_rpm'] = backplane.get_fan_rpm()
    return backplane_status_dict


backplane_fanlevel_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'backplane': {
        'fanLevel': 0.0
    }
}


@app.route('/backplane/fanlevel', methods=['GET', 'PUT'])
def backplane_fanlevel():
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'backplane' not in request_dict:
            return object_not_found('backplane')
        bp_dict = request_dict['backplane']
        if not isinstance(bp_dict, dict):
            return is_not_object('backplane')
        if 'fanLevel' not in bp_dict:
            return float_not_found('fanLevel')
        fan_level = bp_dict['fanLevel']
        if isinstance(fan_level, int):
            fan_level = float(fan_level)
        if not isinstance(fan_level, float):
            return is_not_float('fanLevel')
        if fan_level < 0.0 or fan_level > 1.0:
            return float_out_of_range('fanLevel', fan_level, 0.0, 1.0)
        backplane.set_fan_level(fan_level)
    backplane_fanlevel_dict['timestamp'] = get_timestamp()
    backplane_fanlevel_dict['backplane']['fanLevel'] = backplane.get_fan_level()
    return backplane_fanlevel_dict


@app.route('/backplane/eeprom', methods=['GET', 'POST'])
def backplane_eeprom():
    if request.method == 'POST':
        tmpfile = request.files['file']
        filename = secure_filename(tmpfile.filename)
        if filename != '':
            max_filename_len = EEPROM_FILENAME_BLOCK_SIZE_BYTES - 2
            if len(filename) > max_filename_len:
                abort(400, description=f'File name {filename} too long, must be less than {max_filename_len} characters.')
            contents = tmpfile.read()
            if len(contents) > EEPROM_SIZE_BYTES - EEPROM_FILENAME_BLOCK_SIZE_BYTES - 2:
                abort(400, description=f'File {filename} is too big to fit in eeprom.')
            backplane.store_eeprom_file(filename, contents)
        return redirect('/')
    else:
        filename, contents = backplane.retrieve_eeprom_file()
        if filename == '':
            abort(404, description='No backplane EEPROM data found')
        return Response(
            contents,
            headers = {'Content-disposition': f'attachment; filename={filename}'},
            mimetype = 'text/plain',
            direct_passthrough = True
        )


backplane_slots_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'backplane': {
        'slots': [
        ]
    }
}


@app.route('/backplane/slots', methods=['GET'])
def get_backplane_slots():
    occupied_slots = backplane.get_occupied_slots()
    backplane_slots_dict['timestamp'] = get_timestamp()
    slots_list = backplane_slots_dict['backplane']['slots']
    slots_list.clear()
    for slot in range(1, 13):
        slot_dict = {}
        slot_dict['id'] = slot
        if slot in occupied_slots:
            slot_dict['name'] = backplane.get_name(slot)
            assembly, programmed, comment = backplane.get_info(slot)
            slot_dict['assembly'] = assembly
            slot_dict['size'] = backplane.get_size(slot)
            slot_dict['sisn'] = backplane.get_sisn(slot)
            slot_dict['programmed'] = programmed
            slot_dict['comment'] = comment
        power, current = backplane.get_power_current(slot)
        slot_dict['power'] = power
        slot_dict['current'] = current
        slots_list.append({'slot': slot_dict})
    return backplane_slots_dict


backplane_occupied_slot_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'backplane': {
        'slot': {
            'id': 0,
            'name': 'N/A',
            'assembly': 'unknown',
            'size': '',
            'sisn': 'not found',
            'programmed': '',
            'comment': '',
            'power': False,
            'current': 0.0
        }
    }
}


backplane_empty_slot_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'backplane': {
        'slot': {
            'id': 0,
            'power': False,
            'current': 0.0
        }
    }
}


@app.route('/backplane/slot/<int:slot_id>', methods=['GET'])
def get_backplane_slot(slot_id: int):
    if slot_id < 1 or slot_id > 12:
        abort(404)
    if slot_id in backplane.get_occupied_slots():
        backplane_occupied_slot_dict['timestamp'] = get_timestamp()
        slot_dict = backplane_occupied_slot_dict['backplane']['slot']
        slot_dict['id'] = slot_id
        slot_dict['name'] = backplane.get_name(slot_id)
        assembly, programmed, comment = backplane.get_info(slot_id)
        slot_dict['assembly'] = assembly
        slot_dict['size'] = backplane.get_size(slot_id)
        slot_dict['sisn'] = backplane.get_sisn(slot_id)
        slot_dict['programmed'] = programmed
        slot_dict['comment'] = comment
        power, current = backplane.get_power_current(slot_id)
        slot_dict['power'] = power
        slot_dict['current'] = current
        return backplane_occupied_slot_dict
    else:
        backplane_empty_slot_dict['timestamp'] = get_timestamp()
        slot_dict = backplane_empty_slot_dict['backplane']['slot']
        slot_dict['id'] = slot_id
        power, current = backplane.get_power_current(slot_id)
        slot_dict['power'] = power
        slot_dict['current'] = current
        return backplane_empty_slot_dict


backplane_slot_power_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'backplane': {
        'slot': {
            'id': 0,
            'power': False
        }
    }
}


@app.route('/backplane/slot/<int:slot_id>/power', methods=['GET', 'PUT'])
def backplane_slot_power(slot_id: int):
    if slot_id < 1 or slot_id > 12:
        abort(404)
    if request.method == 'PUT':
        request_dict = request.get_json(cache=False) or {}
        if 'backplane' not in request_dict:
            return object_not_found('backplane')
        bp_dict = request_dict['backplane']
        if not isinstance(bp_dict, dict):
            return is_not_object('backplane')
        if 'slot' not in bp_dict:
            return object_not_found('slot')
        slot_dict = bp_dict['slot']
        if not isinstance(slot_dict, dict):
            return is_not_object('slot')
        if 'id' not in slot_dict:
            return integer_not_found('id')
        idnum = slot_dict['id']
        if not isinstance(idnum, int):
            return is_not_integer('id')
        if idnum != slot_id:
            return bad_integer_value('id', slot_id, idnum)
        if 'power' not in slot_dict:
            return bool_not_found('power')
        power = slot_dict['power']
        if not isinstance(power, bool):
            return is_not_bool('power')
        backplane.set_slot_power(slot_id, power)
    backplane_slot_power_dict['timestamp'] = get_timestamp()
    slot_dict = backplane_slot_power_dict['backplane']['slot']
    slot_dict['id'] = slot_id
    slot_dict['power'] = backplane.get_slot_power(slot_id)
    return backplane_slot_power_dict


@app.route('/backplane/slot/<int:slot_id>/eeprom', methods=['GET', 'POST'])
def slot_eeprom(slot_id: int):
    if slot_id not in backplane.get_occupied_slots():
        abort(404)
    if request.method == 'POST':
        tmpfile = request.files['file']
        filename = secure_filename(tmpfile.filename)
        if filename != '':
            max_filename_len = EEPROM_FILENAME_BLOCK_SIZE_BYTES - 2
            if len(filename) > max_filename_len:
                abort(400, description=f'File name {filename} too long, must be less than {max_filename_len} characters.')
            contents = tmpfile.read()
            if len(contents) > EEPROM_SIZE_BYTES - EEPROM_FILENAME_BLOCK_SIZE_BYTES - 2:
                abort(400, description=f'File {filename} is too big to fit in eeprom.')
            backplane.store_eeprom_file(filename, contents, slot_id)
        return redirect('/')
    else:
        filename, contents = backplane.retrieve_eeprom_file(slot_id)
        if filename == '':
            abort(404, description=f'No EEPROM data found for slot {slot_id}')
        return Response(
            contents,
            headers = {'Content-disposition': f'attachment; filename={filename}'},
            mimetype = 'text/plain',
            direct_passthrough = True
        )


status_dict = {
    'timestamp': '1970-01-01T00:00:00.000Z',
    'name': 'inscrate',
    'software': '0.0.0',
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
        'backplane'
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
