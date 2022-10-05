from unittest import TestCase
import os
import sys
from urllib import response

current_directory = os.path.dirname(__file__)
sys.path.insert(0, current_directory)
sys.modules['focus'] = __import__('mock_focus')
sys.modules['filterwheel'] = __import__('mock_filterwheel')
from oxfocus import app
del sys.modules['focus']
del sys.modules['filterwheel']
sys.path.remove(current_directory)


class TestFocusAPI(TestCase):

    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True

    def test_gets_focus(self):
        response = self.app.get('/focus')
        assert response.status_code == 200
        assert response.json['timestamp']
        focus = response.json['focus']
        assert focus['position'] == 0.0
        assert focus['homing'] is False
        assert focus['moving'] is False
        assert focus['negative_limit'] is False
        assert focus['positive_limit'] is False

    def test_gets_focus_config(self):
        response = self.app.get('/focus/config')
        assert response.status_code == 200
        assert response.json['timestamp']
        focus = response.json['focus']
        assert focus['mechanical_zero_offset'] == 0.0
        assert focus['encoder_disabled'] is False

    def test_gets_focus_homing_status(self):
        response = self.app.get('/focus/homing')
        assert response.status_code == 200
        assert response.json['timestamp']
        focus = response.json['focus']
        assert focus['homing'] == False

    def test_homes_focus(self):
        response = self.app.put('/focus/homing', json={'focus': {'homing': True}})
        assert response.status_code == 200
        assert response.json['timestamp']
        focus = response.json['focus']
        assert focus['homing'] is True
        while focus['homing'] is True:
            focus = self.app.get('/focus/homing').json['focus']
        assert self.app.get('/focus/position').json['focus']['position'] == 0.0

    def test_rejects_homing_when_already_homing(self):
        response = self.app.put('/focus/homing', json={'focus': {'homing': True}})
        assert response.status_code == 200
        response = self.app.put('/focus/homing', json={'focus': {'homing': True}})
        assert response.status_code == 409
        assert 'in motion' in response.json['errmsg']
        focus = response.json['focus']
        assert focus['homing'] is True
        while focus['homing'] is True:
            focus = self.app.get('/focus/homing').json['focus']
        assert self.app.get('/focus/position').json['focus']['position'] == 0.0

    def test_stops_homing(self):
        response = self.app.put('/focus/homing', json={'focus': {'homing': True}})
        assert response.status_code == 200
        response = self.app.put('/focus/homing', json={'focus': {'homing': False}})
        assert response.status_code == 200
        focus = self.app.get('/focus/homing').json['focus']
        assert focus['homing'] is False

    def test_gets_focus_position(self):
        response = self.app.get('/focus/position')
        assert response.status_code == 200
        assert response.json['timestamp']
        focus = response.json['focus']
        assert focus['position'] == 0.0

    def test_gets_focus_moving_status(self):
        response = self.app.get('/focus/moving')
        assert response.status_code == 200
        assert response.json['timestamp']
        focus = response.json['focus']
        assert focus['moving'] == False

    def test_changes_focus_position(self):
        response = self.app.put('/focus/position', json={'focus': {'position': 17.8}})
        assert response.status_code == 200
        assert response.json['timestamp']
        assert response.json['focus']['position']
        focus = self.app.get('/focus/moving').json['focus']
        while focus['moving'] is True:
            focus = self.app.get('/focus/moving').json['focus']
        assert self.app.get('/focus/position').json['focus']['position'] == 17.8
        response = self.app.put('/focus/position', json={'focus': {'position': 0.0}})
        assert response.status_code == 200
        focus = self.app.get('/focus/moving').json['focus']
        while focus['moving'] is True:
            focus = self.app.get('/focus/moving').json['focus']
        assert self.app.get('/focus/position').json['focus']['position'] == 0.0

    def test_rejects_changing_focus_position_when_already_moving(self):
        response = self.app.put('/focus/position', json={'focus': {'position': 17.8}})
        assert response.status_code == 200
        response = self.app.put('/focus/position', json={'focus': {'position': 23.4}})
        assert response.status_code == 409
        focus = self.app.get('/focus/moving').json['focus']
        while focus['moving'] is True:
            focus = self.app.get('/focus/moving').json['focus']
        assert self.app.get('/focus/position').json['focus']['position'] == 17.8
        response = self.app.put('/focus/position', json={'focus': {'position': 0.0}})
        assert response.status_code == 200
        focus = self.app.get('/focus/moving').json['focus']
        while focus['moving'] is True:
            focus = self.app.get('/focus/moving').json['focus']
        assert self.app.get('/focus/position').json['focus']['position'] == 0.0

    def test_stops_position_change(self):
        response = self.app.put('/focus/position', json={'focus': {'position': 12.3}})
        assert response.status_code == 200
        assert self.app.get('/focus/moving').json['focus']['moving'] is True
        response = self.app.put('/focus/moving', json={'focus': {'moving': False}})
        assert response.status_code == 200
        assert self.app.get('/focus/moving').json['focus']['moving'] is False
        response = self.app.put('/focus/position', json={'focus': {'position': 0.0}})
        assert response.status_code == 200
        focus = self.app.get('/focus/moving').json['focus']
        while focus['moving'] is True:
            focus = self.app.get('/focus/moving').json['focus']
        assert self.app.get('/focus/position').json['focus']['position'] == 0.0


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
        assert filterwheel['type']['positions'] == 10
        assert filterwheel['homing'] is False
        assert filterwheel['position'] == 0
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8
        response = self.app.get('/filterwheel/1')
        assert response.status_code == 404

    def test_gets_filterwheel_type(self):
        response = self.app.get('/filterwheel/0/type')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['type']['positions'] == 10
        response = self.app.get('/filterwheel/1/type')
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
        response = self.app.get('/filterwheel/1/position')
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
        response = self.app.get('/filterwheel/1')
        assert response.status_code == 404

    def test_gets_all_filterwheels(self):
        response = self.app.get('/filterwheels')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 1
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['type']['positions'] == 10
        assert filterwheel['homing'] is False
        assert filterwheel['position'] == 0
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8

    def test_gets_all_filterwheel_types(self):
        response = self.app.get('/filterwheels/type')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 1
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['type']['positions'] == 10

    def test_gets_all_filterwheels_homing_status(self):
        response = self.app.get('/filterwheels/homing')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 1
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['homing'] is False

    def test_homes_all_filterwheels(self):
        response = self.app.put(
            '/filterwheels/homing',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'homing': True}}
                ]
            }
        )
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 1
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['homing'] is True
        filterwheels = self.app.get('/filterwheels/homing').json['filterwheels']
        while filterwheels[0]['filterwheel']['homing']:
            filterwheels = self.app.get('/filterwheels/homing').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0

    def test_rejects_homing_all_filterwheels_when_any_are_moving(self):
        response = self.app.put('/filterwheel/0/homing', json={'filterwheel': {'id': 0, 'homing': True}})
        assert response.status_code == 200
        response = self.app.put(
            '/filterwheels/homing',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'homing': True}}
                ]
            }
        )
        assert response.status_code == 409
        assert response.json['errmsg'] == 'filterwheel is currently in motion'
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
                    {'filterwheel': {'id': 0, 'homing': True}}
                ]
            }
        )
        assert response.status_code == 200
        response = self.app.put(
            '/filterwheels/homing',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'homing': False}}
                ]
            }
        )
        assert response.status_code == 200
        filterwheel = self.app.get('/filterwheel/0/homing').json['filterwheel']
        assert filterwheel['homing'] is False

    def test_gets_all_filterwheel_positions(self):
        response = self.app.get('/filterwheels/position')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 1
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['position'] == 0

    def test_changes_all_filterwheel_positions(self):
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 5}}
                ]
            }
        )
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheel = response.json['filterwheels'][0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['position'] == 808
        filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        while filterwheels[0]['filterwheel']['position'] == 808:
            filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 5
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 0}}
                ]
            }
        )
        assert response.status_code == 200
        filterwheels = response.json['filterwheels']
        while filterwheels[0]['filterwheel']['position'] == 808:
            filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0

    def test_rejects_changing_all_filterwheel_positions_when_any_are_moving(self):
        response = self.app.put('/filterwheel/0/position', json={'filterwheel': {'id': 0, 'position': 2}})
        assert response.status_code == 200
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 6}}
                ]
            }
        )
        assert response.status_code == 409
        assert response.json['errmsg'] == 'filterwheel is currently in motion'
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
                    {'filterwheel': {'id': 0, 'position': 5}}
                ]
            }
        )
        assert response.status_code == 200
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 808
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': -1}}
                ]
            }
        )
        assert response.status_code == 200
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == -1
        response = self.app.put(
            '/filterwheels/position',
            json={
                'filterwheels': [
                    {'filterwheel': {'id': 0, 'position': 0}}
                ]
            }
        )
        assert response.status_code == 200
        filterwheels = response.json['filterwheels']
        while filterwheels[0]['filterwheel']['position'] == 808:
            filterwheels = self.app.get('/filterwheels/position').json['filterwheels']
        assert self.app.get('/filterwheel/0/position').json['filterwheel']['position'] == 0

    def test_gets_all_filterwheel_environments(self):
        response = self.app.get('/filterwheels/environment')
        assert response.status_code == 200
        assert response.json['timestamp']
        filterwheels = response.json['filterwheels']
        assert len(filterwheels) == 1
        filterwheel = filterwheels[0]['filterwheel']
        assert filterwheel['id'] == 0
        assert filterwheel['environment']['temperature'] == 22.5
        assert filterwheel['environment']['humidity'] == 49.8
