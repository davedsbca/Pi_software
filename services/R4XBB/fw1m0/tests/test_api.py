from unittest import TestCase
import os
import sys
from urllib import response

current_directory = os.path.dirname(__file__)
sys.path.insert(0, current_directory)
sys.modules['filterwheel'] = __import__('mock_filterwheel')
sys.modules['shutter'] = __import__('mock_shutter')
from webapi import app
del sys.modules['filterwheel']
del sys.modules['shutter']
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
        assert filterwheel['type']['positions'] == 8
        assert filterwheel['homing'] is False
        assert filterwheel['position'] == 0
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8
        response = self.app.get('/filterwheel/4')
        assert response.status_code == 404

    def test_gets_filterwheel_type(self):
        response = self.app.get('/filterwheel/0/type')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['type']['positions'] == 8
        response = self.app.get('/filterwheel/4/type')
        assert response.status_code == 404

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
        response = self.app.get('/filterwheel/4/position')
        assert response.status_code == 404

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
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8
        response = self.app.get('/filterwheel/4')
        assert response.status_code == 404

    def test_gets_all_filterwheels(self):
        response = self.app.get('/filterwheels')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 3
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['type']['positions'] == 8
        assert filterwheel['homing'] is False
        assert filterwheel['position'] == 0
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8
        filterwheel = filterwheels[1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['type']['positions'] == 8
        assert filterwheel['homing'] is False
        assert filterwheel['position'] == 0
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8
        filterwheel = filterwheels[2]['filterwheel']
        assert filterwheel['id'] == 2
        assert filterwheel['type']['positions'] == 8
        assert filterwheel['homing'] is False
        assert filterwheel['position'] == 0
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8

    def test_gets_all_filterwheel_types(self):
        response = self.app.get('/filterwheels/type')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 3
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['type']['positions'] == 8
        filterwheel = filterwheels[1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['type']['positions'] == 8
        filterwheel = filterwheels[2]['filterwheel']
        assert filterwheel['id'] == 2
        assert filterwheel['type']['positions'] == 8

    def test_gets_all_filterwheels_homing_status(self):
        response = self.app.get('/filterwheels/homing')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 3
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['homing'] is False
        filterwheel = filterwheels[1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['homing'] is False
        filterwheel = filterwheels[2]['filterwheel']
        assert filterwheel['id'] == 2
        assert filterwheel['homing'] is False

    def test_homes_all_filterwheels(self):
        response = self.app.put(
            '/filterwheels/homing',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'homing': True}},
                    {'filterwheel': {'id': 1, 'homing': True}},
                    {'filterwheel': {'id': 2, 'homing': True}}
                ]
            }
        )
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 3
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['homing'] is True
        filterwheel = filterwheels[1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['homing'] is True
        filterwheel = filterwheels[2]['filterwheel']
        assert filterwheel['id'] == 2
        assert filterwheel['homing'] is True
        filterwheels = self.app.get('/filterwheels/homing').json['filterwheels']
        while filterwheels[0]['filterwheel']['homing'] or filterwheels[1]['filterwheel']['homing'] or filterwheels[2]['filterwheel']['homing']:
            filterwheels = self.app.get('/filterwheels/homing').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == 0
        assert self.app.get('/filterwheel/2/position').json['filterwheel']['position'] == 0

    def test_rejects_homing_all_filterwheels_when_any_are_moving(self):
        response = self.app.put('/filterwheel/0/homing', json={'filterwheel': {'id': 0, 'homing': True}})
        assert response.status_code == 200
        response = self.app.put(
            '/filterwheels/homing',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'homing': True}},
                    {'filterwheel': {'id': 1, 'homing': True}},
                    {'filterwheel': {'id': 2, 'homing': True}}
                ]
            }
        )
        assert response.status_code == 409
        assert response.json['errmsg'] == 'filterwheel is currently in motion'
        filterwheel = response.json['filterwheels'][1]['filterwheel']
        assert filterwheel['homing'] is False
        filterwheel = response.json['filterwheels'][2]['filterwheel']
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
                    {'filterwheel': {'id': 1, 'homing': True}},
                    {'filterwheel': {'id': 2, 'homing': True}}
                ]
            }
        )
        assert response.status_code == 200
        response = self.app.put(
            '/filterwheels/homing',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'homing': False}},
                    {'filterwheel': {'id': 1, 'homing': False}},
                    {'filterwheel': {'id': 2, 'homing': False}}
                ]
            }
        )
        assert response.status_code == 200
        filterwheel = self.app.get('/filterwheel/0/homing').json['filterwheel']
        assert filterwheel['homing'] is False
        filterwheel = self.app.get('/filterwheel/1/homing').json['filterwheel']
        assert filterwheel['homing'] is False
        filterwheel = self.app.get('/filterwheel/2/homing').json['filterwheel']
        assert filterwheel['homing'] is False

    def test_gets_all_filterwheel_positions(self):
        response = self.app.get('/filterwheels/position')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 3
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['position'] == 0
        filterwheel = filterwheels[1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['position'] == 0
        filterwheel = filterwheels[2]['filterwheel']
        assert filterwheel['id'] == 2
        assert filterwheel['position'] == 0

    def test_changes_all_filterwheel_positions(self):
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 3}},
                    {'filterwheel': {'id': 1, 'position': 5}},
                    {'filterwheel': {'id': 2, 'position': 7}}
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
        filterwheel = response.json['filterwheels'][2]['filterwheel']
        assert filterwheel['id'] == 2
        assert filterwheel['position'] == 808
        filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        while filterwheels[0]['filterwheel']['position'] == 808 or filterwheels[1]['filterwheel']['position'] == 808 or filterwheels[2]['filterwheel']['position'] == 808:
            filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 3
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == 5
        assert self.app.get('/filterwheel/2/position').json['filterwheel']['position'] == 7
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 0}},
                    {'filterwheel': {'id': 1, 'position': 0}},
                    {'filterwheel': {'id': 2, 'position': 0}}
                ]
            }
        )
        assert response.status_code == 200
        filterwheels = response.json['filterwheels']
        while filterwheels[0]['filterwheel']['position'] == 808 or filterwheels[1]['filterwheel']['position'] == 808 or filterwheels[2]['filterwheel']['position'] == 808:
            filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == 0
        assert self.app.get('/filterwheel/2/position').json['filterwheel']['position'] == 0

    def test_rejects_changing_all_filterwheel_positions_when_any_are_moving(self):
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': 2}})
        assert response.status_code == 200
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 6}},
                    {'filterwheel': {'id': 1, 'position': 4}},
                    {'filterwheel': {'id': 2, 'position': 2}}
                ]
            }
        )
        assert response.status_code == 409
        assert response.json['errmsg'] == 'filterwheel is currently in motion'
        filterwheel = response.json['filterwheels'][1]['filterwheel']
        assert filterwheel['position'] == 0
        filterwheel = response.json['filterwheels'][2]['filterwheel']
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
                    {'filterwheel': {'id': 0, 'position': 3}},
                    {'filterwheel': {'id': 1, 'position': 5}},
                    {'filterwheel': {'id': 2, 'position': 7}}
                ]
            }
        )
        assert response.status_code == 200
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 808
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == 808
        assert self.app.get('/filterwheel/2/position').json['filterwheel']['position'] == 808
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': -1}},
                    {'filterwheel': {'id': 1, 'position': -1}},
                    {'filterwheel': {'id': 2, 'position': -1}}
                ]
            }
        )
        assert response.status_code == 200
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == -1
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == -1
        assert self.app.get('/filterwheel/2/position').json['filterwheel']['position'] == -1
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 0}},
                    {'filterwheel': {'id': 1, 'position': 0}},
                    {'filterwheel': {'id': 2, 'position': 0}}
                ]
            }
        )
        assert response.status_code == 200
        filterwheels = response.json['filterwheels']
        while filterwheels[0]['filterwheel']['position'] == 808 or filterwheels[1]['filterwheel']['position'] == 808 or filterwheels[2]['filterwheel']['position'] == 808:
            filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0
        assert self.app.get('/filterwheel/1/position').json['filterwheel']['position'] == 0
        assert self.app.get('/filterwheel/2/position').json['filterwheel']['position'] == 0

    def test_gets_all_filterwheel_environments(self):
        response = self.app.get('/filterwheels/environment')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 3
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8
        filterwheel = filterwheels[1]['filterwheel']
        assert filterwheel['id'] == 1
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8
        filterwheel = filterwheels[2]['filterwheel']
        assert filterwheel['id'] == 2
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8


class TestShutterAPI(TestCase):

    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True

    def test_gets_shutter(self):
        response = self.app.get('/shutter')
        assert response.status_code == 200
        assert response.json['timestamp']
        shutter = response.json['shutter']
        assert shutter['exposing'] is False
        assert shutter['homing'] is False
        assert shutter['moving'] is False
        assert shutter['open'] is False
        assert shutter['position'] == 0.0

    def test_gets_shutter_config(self):
        response = self.app.get('/shutter/config')
        assert response.status_code == 200
        assert response.json['timestamp']
        shutter = response.json['shutter']
        assert shutter['mechanical_zero_offset'] == 0.0
        assert shutter['open_position'] == -112.1
        assert shutter['close_1_position'] == 0.0
        assert shutter['close_2_position'] == -224.2

    def test_gets_shutter_homing_status(self):
        response = self.app.get('/shutter/homing')
        assert response.status_code == 200
        assert response.json['timestamp']
        shutter = response.json['shutter']
        assert shutter['homing'] == False

    def test_homes_shutter(self):
        response = self.app.put('/shutter/homing', json={'shutter': {'homing': True}})
        assert response.status_code == 200
        assert response.json['timestamp']
        shutter = response.json['shutter']
        assert shutter['homing'] is True
        while shutter['homing'] is True:
            shutter = self.app.get('/shutter/homing').json['shutter']
        assert self.app.get('/shutter/position').json['shutter']['position'] == 0.0

    def test_rejects_homing_when_already_homing(self):
        response = self.app.put('/shutter/homing', json={'shutter': {'homing': True}})
        assert response.status_code == 200
        response = self.app.put('/shutter/homing', json={'shutter': {'homing': True}})
        assert response.status_code == 409
        assert 'in motion' in response.json['errmsg']
        shutter = response.json['shutter']
        assert shutter['homing'] is True
        while shutter['homing'] is True:
            shutter = self.app.get('/shutter/homing').json['shutter']
        assert self.app.get('/shutter/position').json['shutter']['position'] == 0.0

    def test_stops_homing(self):
        response = self.app.put('/shutter/homing', json={'shutter': {'homing': True}})
        assert response.status_code == 200
        response = self.app.put('/shutter/homing', json={'shutter': {'homing': False}})
        assert response.status_code == 200
        shutter = self.app.get('/shutter/homing').json['shutter']
        assert shutter['homing'] is False

    def test_gets_shutter_position(self):
        response = self.app.get('/shutter/position')
        assert response.status_code == 200
        assert response.json['timestamp']
        shutter = response.json['shutter']
        assert shutter['position'] == 0.0

    def test_gets_shutter_moving_status(self):
        response = self.app.get('/shutter/moving')
        assert response.status_code == 200
        assert response.json['timestamp']
        shutter = response.json['shutter']
        assert shutter['moving'] == False

    def test_changes_shutter_position(self):
        response = self.app.put('/shutter/position', json={'shutter': {'position': 17.8}})
        assert response.status_code == 200
        assert response.json['timestamp']
        assert response.json['shutter']['position']
        shutter = self.app.get('/shutter/moving').json['shutter']
        while shutter['moving'] is True:
            shutter = self.app.get('/shutter/moving').json['shutter']
        assert self.app.get('/shutter/position').json['shutter']['position'] == 17.8
        response = self.app.put('/shutter/position', json={'shutter': {'position': 0.0}})
        assert response.status_code == 200
        shutter = self.app.get('/shutter/moving').json['shutter']
        while shutter['moving'] is True:
            shutter = self.app.get('/shutter/moving').json['shutter']
        assert self.app.get('/shutter/position').json['shutter']['position'] == 0.0

    def test_rejects_changing_shutter_position_when_already_moving(self):
        response = self.app.put('/shutter/position', json={'shutter': {'position': 17.8}})
        assert response.status_code == 200
        response = self.app.put('/shutter/position', json={'shutter': {'position': 23.4}})
        assert response.status_code == 409
        shutter = self.app.get('/shutter/moving').json['shutter']
        while shutter['moving'] is True:
            shutter = self.app.get('/shutter/moving').json['shutter']
        assert self.app.get('/shutter/position').json['shutter']['position'] == 17.8
        response = self.app.put('/shutter/position', json={'shutter': {'position': 0.0}})
        assert response.status_code == 200
        shutter = self.app.get('/shutter/moving').json['shutter']
        while shutter['moving'] is True:
            shutter = self.app.get('/shutter/moving').json['shutter']
        assert self.app.get('/shutter/position').json['shutter']['position'] == 0.0

    def test_stops_position_change(self):
        response = self.app.put('/shutter/position', json={'shutter': {'position': 12.3}})
        assert response.status_code == 200
        assert self.app.get('/shutter/moving').json['shutter']['moving'] is True
        response = self.app.put('/shutter/moving', json={'shutter': {'moving': False}})
        assert response.status_code == 200
        assert self.app.get('/shutter/moving').json['shutter']['moving'] is False
        response = self.app.put('/shutter/position', json={'shutter': {'position': 0.0}})
        assert response.status_code == 200
        shutter = self.app.get('/shutter/moving').json['shutter']
        while shutter['moving'] is True:
            shutter = self.app.get('/shutter/moving').json['shutter']
        assert self.app.get('/shutter/position').json['shutter']['position'] == 0.0

    def test_gets_shutter_exposing_status(self):
        response = self.app.get('/shutter/exposing')
        assert response.status_code == 200
        assert response.json['timestamp']
        shutter = response.json['shutter']
        assert shutter['exposing'] is False

    def test_takes_exposure(self):
        response = self.app.put(
            '/shutter/exposure',
            json={
                'shutter': {
                    'exposure': {
                        'duration': 1.0,
                        'light': True
                    }
                }
            }
        )
        assert response.status_code == 200
        assert response.json['timestamp']
        exposure = response.json['shutter']['exposure']
        assert exposure['duration'] == 1.0
        assert exposure['light'] is True
        assert exposure['utstop'] == 0.0
        shutter = self.app.get('/shutter/exposing').json['shutter']
        assert shutter['exposing'] is True
        while shutter['exposing'] is True:
            shutter = self.app.get('/shutter/exposing').json['shutter']
        response = self.app.get('/shutter/exposure')
        assert response.status_code == 200
        assert response.json['timestamp']
        exposure = response.json['shutter']['exposure']
        assert exposure['duration'] == 1.0
        assert exposure['light'] is True
        assert exposure['utstop'] > exposure['utstart']
        assert exposure['utstop'] - exposure['utstart'] == 1.0
        assert exposure['clock_error'] == 0.000123

    def test_rejects_exposure_when_already_exposing(self):
        response = self.app.put(
            '/shutter/exposure',
            json={
                'shutter': {
                    'exposure': {
                        'duration': 1.0,
                        'light': True
                    }
                }
            }
        )
        assert response.status_code == 200
        response = self.app.put(
            '/shutter/exposure',
            json={
                'shutter': {
                    'exposure': {
                        'duration': 1.0,
                        'light': True
                    }
                }
            }
        )
        assert response.status_code == 409
        shutter = self.app.get('/shutter/exposing').json['shutter']
        while shutter['exposing'] is True:
            shutter = self.app.get('/shutter/exposing').json['shutter']

    def test_stops_exposure(self):
        response = self.app.put(
            '/shutter/exposure',
            json={
                'shutter': {
                    'exposure': {
                        'duration': 1.0,
                        'light': True
                    }
                }
            }
        )
        assert response.status_code == 200
        shutter = self.app.get('/shutter/exposing').json['shutter']
        assert shutter['exposing'] is True
        response = self.app.put('/shutter/exposing', json={'shutter': {'exposing': False}})
        assert response.status_code == 200
        shutter = self.app.get('/shutter/exposing').json['shutter']
        assert shutter['exposing'] is False
