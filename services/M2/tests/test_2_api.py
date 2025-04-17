from unittest import TestCase
import os
import sys
from urllib import response

from pole import POLE_USTEPS_PER_MM
POLE_MM_PER_STEP = 1 / POLE_USTEPS_PER_MM

current_directory = os.path.dirname(__file__)
sys.path.insert(0, current_directory)
sys.modules['m2'] = __import__('mock_m2')
from webapi import app
del sys.modules['m2']
sys.path.remove(current_directory)


class TestM2API(TestCase):

    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True

    def test_gets_m2_status(self):
        response = self.app.get('/m2/status')
        assert response.status_code == 200
        assert response.json['timestamp']
        m2 = response.json['m2']
        assert m2['focus'] == 0.0
        assert m2['pitch'] == 0.0
        assert m2['roll'] == 0.0
        pole = m2['pole']
        assert pole['position'] == 0.0
        assert pole['negative_limit'] is False
        assert pole['positive_limit'] is False
        pole_left = m2['pole_left']
        assert pole_left['position'] == 0.0
        assert pole_left['negative_limit'] is False
        assert pole_left['positive_limit'] is False
        pole_right = m2['pole_right']
        assert pole_right['position'] == 0.0
        assert pole_right['negative_limit'] is False
        assert pole_right['positive_limit'] is False
        assert m2['moving'] is False
        assert m2['homed'] is False
        assert m2['ir1_degc'] == 21.0
        assert m2['ir2_degc'] == 22.0
        assert m2['ir3_degc'] == 23.0
        assert m2['board_degc'] == 24.0
        assert m2['ota_truss_node_degc'] == 25.0
        assert m2['ota_mid_truss_degc'] == 26.0
        assert m2['fan_level'] == 1.0
        assert m2['fan_rpm'] == 3600

    def test_gets_m2_config(self):
        response = self.app.get('/m2/config')
        assert response.status_code == 200
        assert response.json['timestamp']
        m2 = response.json['m2']
        assert m2['fan_volts'] == 5
        pole = m2['pole']
        assert pole['motor_drive_current'] == 1.0
        assert pole['motor_hold_current'] == 0.0
        assert pole['mechanical_zero_offset'] == 0.0
        pole_left = m2['pole_left']
        assert pole_left['motor_drive_current'] == 1.0
        assert pole_left['motor_hold_current'] == 0.0
        assert pole_left['mechanical_zero_offset'] == 0.0
        pole_right = m2['pole_right']
        assert pole_right['motor_drive_current'] == 1.0
        assert pole_right['motor_hold_current'] == 0.0
        assert pole_right['mechanical_zero_offset'] == 0.0
        software_limits = m2['software_limits']
        assert software_limits['negative_limit'] == -4.5
        assert software_limits['positive_limit'] == 4.5
        assert software_limits['maximum_tilt'] == 14240.0

    def test_gets_m2_homed_status(self):
        response = self.app.get('/m2/homed')
        assert response.status_code == 200
        assert response.json['timestamp']
        m2 = response.json['m2']
        assert m2['homed'] == False

    def test_homes_m2(self):
        response = self.app.put('/m2/homed', json={'m2': {'homed': True}})
        assert response.status_code == 200
        assert response.json['timestamp']
        m2 = response.json['m2']
        assert m2['homed'] is True
        m2 = self.app.get('/m2/moving').json['m2']
        while m2['moving'] is True:
            m2 = self.app.get('/m2/moving').json['m2']
        m2 = self.app.get('/m2/position').json['m2']
        assert m2['focus'] == 0.0
        assert m2['pitch'] == 0.0
        assert m2['roll'] == 0.0
        pole = m2['pole']
        assert pole['position'] == 0.0
        assert pole['negative_limit'] is False
        assert pole['positive_limit'] is False
        pole_left = m2['pole_left']
        assert pole_left['position'] == 0.0
        assert pole_left['negative_limit'] is False
        assert pole_left['positive_limit'] is False
        pole_right = m2['pole_right']
        assert pole_right['position'] == 0.0
        assert pole_right['negative_limit'] is False
        assert pole_right['positive_limit'] is False
        assert m2['moving'] is False
        assert m2['homed'] is True

    def test_rejects_homed_when_already_homing(self):
        response = self.app.put('/m2/homed', json={'m2': {'homed': True}})
        assert response.status_code == 200
        response = self.app.put('/m2/homed', json={'m2': {'homed': True}})
        assert response.status_code == 409
        assert 'in motion' in response.json['errmsg']
        m2 = response.json['m2']
        assert m2['homed'] is True
        m2 = self.app.get('/m2/moving').json['m2']
        while m2['moving'] is True:
            m2 = self.app.get('/m2/moving').json['m2']
        assert self.app.get('/m2/focus').json['m2']['focus'] == 0.0

    def test_gets_m2_focus(self):
        response = self.app.get('/m2/focus')
        assert response.status_code == 200
        assert response.json['timestamp']
        m2 = response.json['m2']
        assert m2['focus'] == 0.0

    def test_gets_m2_moving_status(self):
        response = self.app.get('/m2/moving')
        assert response.status_code == 200
        assert response.json['timestamp']
        m2 = response.json['m2']
        assert m2['moving'] == False

    def test_changes_m2_focus(self):
        response = self.app.put('/m2/focus', json={'m2': {'focus': 1.8}})
        assert response.status_code == 200
        assert response.json['timestamp']
        assert response.json['m2']['focus']
        m2 = self.app.get('/m2/moving').json['m2']
        while m2['moving'] is True:
            m2 = self.app.get('/m2/moving').json['m2']
        assert abs(self.app.get('/m2/focus').json['m2']['focus'] - 1.8) < POLE_MM_PER_STEP
        response = self.app.put('/m2/focus', json={'m2': {'focus': 0.0}})
        assert response.status_code == 200
        m2 = self.app.get('/m2/moving').json['m2']
        while m2['moving'] is True:
            m2 = self.app.get('/m2/moving').json['m2']
        assert self.app.get('/m2/focus').json['m2']['focus'] == 0.0

    def test_rejects_changing_m2_focus_when_already_moving(self):
        response = self.app.put('/m2/focus', json={'m2': {'focus': 2.4}})
        assert response.status_code == 200
        response = self.app.put('/m2/focus', json={'m2': {'focus': 3.2}})
        assert response.status_code == 409
        m2 = self.app.get('/m2/moving').json['m2']
        while m2['moving'] is True:
            m2 = self.app.get('/m2/moving').json['m2']
        assert abs(self.app.get('/m2/focus').json['m2']['focus'] - 2.4) < POLE_MM_PER_STEP
        response = self.app.put('/m2/focus', json={'m2': {'focus': 0.0}})
        assert response.status_code == 200
        m2 = self.app.get('/m2/moving').json['m2']
        while m2['moving'] is True:
            m2 = self.app.get('/m2/moving').json['m2']
        assert self.app.get('/m2/focus').json['m2']['focus'] == 0.0

    def test_stops_position_change(self):
        response = self.app.put('/m2/focus', json={'m2': {'focus': 2.7}})
        assert response.status_code == 200
        assert self.app.get('/m2/moving').json['m2']['moving'] is True
        response = self.app.put('/m2/moving', json={'m2': {'moving': False}})
        assert response.status_code == 200
        assert self.app.get('/m2/moving').json['m2']['moving'] is False
        response = self.app.put('/m2/focus', json={'m2': {'focus': 0.0}})
        assert response.status_code == 200
        m2 = self.app.get('/m2/moving').json['m2']
        while m2['moving'] is True:
            m2 = self.app.get('/m2/moving').json['m2']
        assert self.app.get('/m2/focus').json['m2']['focus'] == 0.0
