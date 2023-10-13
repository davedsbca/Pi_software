from unittest import TestCase
import os
import sys

current_directory = os.path.dirname(__file__)
sys.path.insert(0, current_directory)
sys.modules['filterwheel'] = __import__('mock_filterwheel')
from webapi import app
del sys.modules['filterwheel']
sys.path.remove(current_directory)


class TestFilterwheelAPI(TestCase):

    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True

    def test_gets_filterwheel(self):
        response = self.app.get('/filterwheel/0')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['type']['positions'] == 14
        assert filterwheel['homing'] is False
        assert filterwheel['position'] == 0
        assert filterwheel['environment']['temperature'] == 23.0
        assert filterwheel['environment']['humidity'] == 50.0
        response = self.app.get('/filterwheel/1')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['type']['positions'] == 10
        assert filterwheel['homing'] is False
        assert filterwheel['position'] == 0
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8

    def test_gets_filterwheel_type(self):
        response = self.app.get('/filterwheel/0/type')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['type']['positions'] == 14
        response = self.app.get('/filterwheel/1/type')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['type']['positions'] == 10

    def test_gets_filterwheel_homing_status(self):
        response = self.app.get('/filterwheel/0/homing')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['homing'] is False

    def test_homes_filterwheel(self):
        response = self.app.put('/filterwheel/0/homing', json={'filterwheel': {'id': 0, 'homing': True}})
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['homing'] is True
        while filterwheel['homing'] is True:
            filterwheel = self.app.get('/filterwheel/0/homing').json['filterwheel']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0

    def test_rejects_homing_moving_filterwheel(self):
        response = self.app.put('/filterwheel/0/homing', json={'filterwheel': {'id': 0, 'homing': True}})
        assert response.status_code == 200
        response = self.app.put('/filterwheel/0/homing', json={'filterwheel': {'id': 0, 'homing': True}})
        assert response.status_code == 409
        assert response.json['errmsg'] == 'filterwheel is currently in motion'
        filterwheel = response.json['filterwheel']
        assert filterwheel['homing'] is True
        while filterwheel['homing'] is True:
            filterwheel = self.app.get('/filterwheel/0/homing').json['filterwheel']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0

    def test_stops_homing(self):
        response = self.app.put('/filterwheel/0/homing', json={'filterwheel': {'id': 0, 'homing': True}})
        assert response.status_code == 200
        response = self.app.put('/filterwheel/0/homing', json={'filterwheel': {'id': 0, 'homing': False}})
        assert response.status_code == 200
        filterwheel = self.app.get('/filterwheel/0/homing').json['filterwheel']
        assert filterwheel['homing'] is False

    def test_gets_position(self):
        response = self.app.get('/filterwheel/0/position')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['position'] == 0
        response = self.app.get('/filterwheel/1/position')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['position'] == 0

    def test_changes_position(self):
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': 5}})
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['position'] == 808
        while filterwheel['position'] == 808:
            filterwheel = self.app.get('/filterwheel/0/position').json['filterwheel']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 5
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': 0}})
        assert response.status_code == 200
        filterwheel = response.json['filterwheel']
        while filterwheel['position'] == 808:
            filterwheel = self.app.get('/filterwheel/0/position').json['filterwheel']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0

    def test_rejects_changing_position_of_moving_filterwheel(self):
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': 3}})
        assert response.status_code == 200
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': 7}})
        assert response.status_code == 409
        assert response.json['errmsg'] == 'filterwheel is currently in motion'
        filterwheel = response.json['filterwheel']
        assert filterwheel['position'] == 808
        while filterwheel['position'] == 808:
            filterwheel = self.app.get('/filterwheel/0/position').json['filterwheel']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 3
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': 0}})
        assert response.status_code == 200
        filterwheel = response.json['filterwheel']
        while filterwheel['position'] == 808:
            filterwheel = self.app.get('/filterwheel/0/position').json['filterwheel']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0

    def test_stops_position_change(self):
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': 5}})
        assert response.status_code == 200
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 808
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': -1}})
        assert response.status_code == 200
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == -1
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': 0}})
        assert response.status_code == 200
        filterwheel = response.json['filterwheel']
        while filterwheel['position'] == 808:
            filterwheel = self.app.get('/filterwheel/0/position').json['filterwheel']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0

    def test_gets_environment(self):
        response = self.app.get('/filterwheel/0')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['environment']['temperature'] == 23.0
        assert filterwheel['environment']['humidity'] == 50.0
        response = self.app.get('/filterwheel/1')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8

    def test_gets_all_filterwheels(self):
        response = self.app.get('/filterwheels')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheels'][0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['type']['positions'] == 14
        assert filterwheel['homing'] is False
        assert filterwheel['position'] == 0
        assert filterwheel['environment']['temperature'] == 23.0
        assert filterwheel['environment']['humidity'] == 50.0
        filterwheel = response.json['filterwheels'][1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['type']['positions'] == 10
        assert filterwheel['homing'] is False
        assert filterwheel['position'] == 0
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8

    def test_gets_all_filterwheel_types(self):
        response = self.app.get('/filterwheels/type')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheels'][0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['type']['positions'] == 14
        filterwheel = response.json['filterwheels'][1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['type']['positions'] == 10

    def test_gets_all_filterwheels_homing_status(self):
        response = self.app.get('/filterwheels/homing')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheels'][0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['homing'] is False
        filterwheel = response.json['filterwheels'][1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['homing'] is False

    def test_homes_all_filterwheels(self):
        response = self.app.put(
            '/filterwheels/homing',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'homing': True}},
                    {'filterwheel': {'id': 1, 'homing': True}}
                ]
            }
        )
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheels'][0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['homing'] is True
        filterwheel = response.json['filterwheels'][1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['homing'] is True
        filterwheels = self.app.get('/filterwheels/homing').json['filterwheels']
        while filterwheels[0]['filterwheel']['homing'] or filterwheels[1]['filterwheel']['homing']:
            filterwheels = self.app.get('/filterwheels/homing').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == 0

    def test_rejects_homing_all_filterwheels_when_any_are_moving(self):
        response = self.app.put('/filterwheel/0/homing', json={'filterwheel': {'id': 0, 'homing': True}})
        assert response.status_code == 200
        response = self.app.put(
            '/filterwheels/homing',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'homing': True}},
                    {'filterwheel': {'id': 1, 'homing': True}}
                ]
            }
        )
        assert response.status_code == 409
        assert response.json['errmsg'] == 'filterwheel is currently in motion'
        filterwheel = response.json['filterwheels'][1]['filterwheel']
        assert filterwheel['homing'] is False
        filterwheel = response.json['filterwheels'][0]['filterwheel']
        assert filterwheel['homing'] is True
        while filterwheel['homing'] is True:
            filterwheel = self.app.get('/filterwheel/0/homing').json['filterwheel']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0

    def test_stops_all_filterwheels_homing(self):
        response = self.app.put(
            '/filterwheels/homing',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'homing': True}},
                    {'filterwheel': {'id': 1, 'homing': True}}
                ]
            }
        )
        assert response.status_code == 200
        response = self.app.put(
            '/filterwheels/homing',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'homing': False}},
                    {'filterwheel': {'id': 1, 'homing': False}}
                ]
            }
        )
        assert response.status_code == 200
        assert self.app.get('/filterwheel/0/homing').json['filterwheel']['homing'] is False
        assert self.app.get('/filterwheel/1/homing').json['filterwheel']['homing'] is False

    def test_gets_all_filterwheel_positions(self):
        response = self.app.get('/filterwheels/position')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheels'][0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['position'] == 0
        filterwheel = response.json['filterwheels'][1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['position'] == 0

    def test_changes_all_filterwheel_positions(self):
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 5}},
                    {'filterwheel': {'id': 1, 'position': 7}}
                ]
            }
        )
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheels'][0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['position'] == 808
        filterwheel = response.json['filterwheels'][1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['position'] == 808
        filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        while filterwheels[0]['filterwheel']['position'] == 808 or filterwheels[1]['filterwheel']['position'] == 808:
            filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 5
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == 7
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 0}},
                    {'filterwheel': {'id': 1, 'position': 0}}
                ]
            }
        )
        assert response.status_code == 200
        filterwheels = response.json['filterwheels']
        while filterwheels[0]['filterwheel']['position'] == 808 or filterwheels[1]['filterwheel']['position'] == 808:
            filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == 0

    def test_rejects_changing_all_filterwheel_positions_when_any_are_moving(self):
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': 2}})
        assert response.status_code == 200
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 6}},
                    {'filterwheel': {'id': 1, 'position': 4}}
                ]
            }
        )
        assert response.status_code == 409
        assert response.json['errmsg'] == 'filterwheel is currently in motion'
        filterwheel = response.json['filterwheels'][1]['filterwheel']
        assert filterwheel['position'] == 0
        filterwheel = response.json['filterwheels'][0]['filterwheel']
        assert filterwheel['position'] == 808
        while filterwheel['position'] == 808:
            filterwheel = self.app.get('/filterwheel/0/position').json['filterwheel']
        assert filterwheel['position'] == 2
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': 0}})
        assert response.status_code == 200
        filterwheel = response.json['filterwheel']
        while filterwheel['position'] == 808:
            filterwheel = self.app.get('/filterwheel/0/position').json['filterwheel']
        assert filterwheel['position'] == 0

    def test_stops_all_filterwheels_position_change(self):
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 5}},
                    {'filterwheel': {'id': 1, 'position': 7}}
                ]
            }
        )
        assert response.status_code == 200
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 808
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == 808
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': -1}},
                    {'filterwheel': {'id': 1, 'position': -1}}
                ]
            }
        )
        assert response.status_code == 200
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == -1
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == -1
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 0}},
                    {'filterwheel': {'id': 1, 'position': 0}}
                ]
            }
        )
        assert response.status_code == 200
        filterwheels = response.json['filterwheels']
        while filterwheels[0]['filterwheel']['position'] == 808 or filterwheels[1]['filterwheel']['position'] == 808:
            filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == 0

    def test_gets_all_filterwheel_environments(self):
        response = self.app.get('/filterwheels/environment')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheels'][0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['environment']['temperature'] == 23.0
        assert filterwheel['environment']['humidity'] == 50.0
        filterwheel = response.json['filterwheels'][1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8

