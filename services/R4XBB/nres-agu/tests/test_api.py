from unittest import TestCase
import os
import sys
from urllib import response

current_directory = os.path.dirname(__file__)
sys.path.insert(0, current_directory)
sys.modules['aguwheel'] = __import__('mock_aguwheel')
from webapi import app
del sys.modules['aguwheel']
sys.path.remove(current_directory)


class TestAGUWheelAPI(TestCase):

    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True

    def test_gets_aguwheel(self):
        response = self.app.get('/aguwheel')
        assert response.status_code == 200
        assert response.json['timestamp']
        aguwheel =response.json['aguwheel']
        assert aguwheel['homing'] is False
        assert aguwheel['position'] == 0

    def test_gets_aguwheel_homing_status(self):
        response = self.app.get('/aguwheel/homing')
        assert response.status_code == 200
        assert response.json['timestamp']
        aguwheel =response.json['aguwheel']
        assert aguwheel['homing'] is False

    def test_homes_aguwheel(self):
        response = self.app.put('/aguwheel/homing', json={'aguwheel': {'homing': True}})
        assert response.status_code == 200
        assert response.json['timestamp']
        aguwheel =response.json['aguwheel']
        assert aguwheel['homing'] is True
        while aguwheel['homing'] is True:
            aguwheel =self.app.get('/aguwheel/homing').json['aguwheel']
        assert self.app.get('/aguwheel/position').json['aguwheel']['position'] == 0

    def test_rejects_homing_moving_aguwheel(self):
        response = self.app.put('/aguwheel/homing', json={'aguwheel': {'homing': True}})
        assert response.status_code == 200
        response = self.app.put('/aguwheel/homing', json={'aguwheel': {'homing': True}})
        assert response.status_code == 409
        assert response.json['errmsg'] == 'wheel is currently in motion'
        aguwheel =response.json['aguwheel']
        assert aguwheel['homing'] is True
        while aguwheel['homing'] is True:
            aguwheel =self.app.get('/aguwheel/homing').json['aguwheel']
        assert self.app.get('/aguwheel/position').json['aguwheel']['position'] == 0

    def test_stops_homing(self):
        response = self.app.put('/aguwheel/homing', json={'aguwheel': {'homing': True}})
        assert response.status_code == 200
        response = self.app.put('/aguwheel/homing', json={'aguwheel': {'homing': False}})
        assert response.status_code == 200
        aguwheel =self.app.get('/aguwheel/homing').json['aguwheel']
        assert aguwheel['homing'] is False

    def test_gets_position(self):
        response = self.app.get('/aguwheel/position')
        assert response.status_code == 200
        assert response.json['timestamp']
        aguwheel =response.json['aguwheel']
        assert aguwheel['position'] == 0

    def test_changes_position(self):
        response = self.app.put('/aguwheel/position', json={'aguwheel': {'position': 3}})
        assert response.status_code == 200
        assert response.json['timestamp']
        aguwheel =response.json['aguwheel']
        assert aguwheel['position'] == 808
        while aguwheel['position'] == 808:
            aguwheel =self.app.get('/aguwheel/position').json['aguwheel']
        assert self.app.get('/aguwheel/position').json['aguwheel']['position'] == 3
        response = self.app.put('/aguwheel/position', json={'aguwheel': {'position': 0}})
        assert response.status_code == 200
        aguwheel =response.json['aguwheel']
        while aguwheel['position'] == 808:
            aguwheel =self.app.get('/aguwheel/position').json['aguwheel']
        assert self.app.get('/aguwheel/position').json['aguwheel']['position'] == 0

    def test_rejects_changing_position_of_moving_aguwheel(self):
        response = self.app.put('/aguwheel/position', json={'aguwheel': {'position': 3}})
        assert response.status_code == 200
        response = self.app.put('/aguwheel/position', json={'aguwheel': {'position': 4}})
        assert response.status_code == 409
        assert response.json['errmsg'] == 'wheel is currently in motion'
        aguwheel =response.json['aguwheel']
        assert aguwheel['position'] == 808
        while aguwheel['position'] == 808:
            aguwheel =self.app.get('/aguwheel/position').json['aguwheel']
        assert self.app.get('/aguwheel/position').json['aguwheel']['position'] == 3
        response = self.app.put('/aguwheel/position', json={'aguwheel': {'position': 0}})
        assert response.status_code == 200
        aguwheel =response.json['aguwheel']
        while aguwheel['position'] == 808:
            aguwheel =self.app.get('/aguwheel/position').json['aguwheel']
        assert self.app.get('/aguwheel/position').json['aguwheel']['position'] == 0

    def test_stops_position_change(self):
        response = self.app.put('/aguwheel/position', json={'aguwheel': {'position': 2}})
        assert response.status_code == 200
        assert self.app.get('/aguwheel/position').json['aguwheel']['position'] == 808
        response = self.app.put('/aguwheel/position', json={'aguwheel': {'position': -1}})
        assert response.status_code == 200
        assert self.app.get('/aguwheel/position').json['aguwheel']['position'] == -1
        response = self.app.put('/aguwheel/position', json={'aguwheel': {'position': 0}})
        assert response.status_code == 200
        aguwheel =response.json['aguwheel']
        while aguwheel['position'] == 808:
            aguwheel =self.app.get('/aguwheel/position').json['aguwheel']
        assert self.app.get('/aguwheel/position').json['aguwheel']['position'] == 0

