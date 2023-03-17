from unittest import TestCase
import os
import sys
from urllib import response

current_directory = os.path.dirname(__file__)
sys.path.insert(0, current_directory)
sys.modules['backplane'] = __import__('mock_backplane')
from webapi import app
del sys.modules['backplane']
sys.path.remove(current_directory)


class TestBackplaneAPI(TestCase):

    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True

    def test_gets_backplane(self):
        response = self.app.get('/backplane')
        assert response.status_code == 200
        assert response.json['timestamp']
        backplane = response.json['backplane']
        assert backplane['version'] == '1.0.0'
        assert backplane['sisn'] == '0000a1b2c3d4'
        assert backplane['name'] == 'Long Instrument Crate'
        assert backplane['size'] == '2x6L'
        assert backplane['inletTemp'] == 23.3
        assert backplane['outletTemp'] == 25.5
        assert backplane['fanEnabled'] is True
        assert backplane['fanError'] is False
        assert backplane['fanRunning'] is True
        assert backplane['fanLevel'] == 1.0
        slots = backplane['slots']
        assert len(slots) == 12
        for id, slot in enumerate(slots, start = 1):
            slot = slot['slot']
            assert slot['id'] == id
            if id == 3:
                assert slot['occupied'] is True
                assert slot['power'] is True
                assert slot['current'] == 0.075
                assert slot['name'] == 'OxFocus Mechanism Controller'
                assert slot['sisn'] == '000033333333'
            elif id == 5:
                assert slot['occupied'] is True
                assert slot['power'] is True
                assert slot['current'] == 0.9
                assert slot['name'] == 'M1 Cell Controller'
                assert slot['sisn'] == '000055555555'
            elif id == 7:
                assert slot['occupied'] is True
                assert slot['power'] is True
                assert slot['current'] == 0.105
                assert slot['name'] == 'USB Fiber Extender Module'
                assert slot['sisn'] == '000077777777'
            elif id == 9:
                assert slot['occupied'] is True
                assert slot['power'] is True
                assert slot['current'] == 0.2
                assert slot['name'] == 'NRES-AGU Mechanism Controller'
                assert slot['sisn'] == '000099999999'
            elif id == 11:
                assert slot['occupied'] is True
                assert slot['power'] is True
                assert slot['current'] == 0.044
                assert slot['name'] == 'Archon PSM'
                assert slot['sisn'] == '0000bbbbbbbb'
            else:
                assert slot['occupied'] is False
                assert slot['power'] is False
                assert slot['current'] == 0.006
                assert slot['name'] == 'N/A'
                assert slot['sisn'] == 'not found'

    def test_gets_fan_level(self):
        response = self.app.get('/backplane/fanlevel')
        assert response.status_code == 200
        assert response.json['timestamp']
        assert response.json['backplane']['fanLevel'] == 1.0

    def test_sets_fan_level(self):
        response = self.app.get('/backplane/fanlevel')
        assert response.json['backplane']['fanLevel'] == 1.0
        response = self.app.put(
            '/backplane/fanlevel',
            json={
                'backplane': {'fanLevel': 0.5}
            }
        )
        assert response.status_code == 200
        response = self.app.get('/backplane/fanlevel')
        assert response.json['backplane']['fanLevel'] == 0.5
        response = self.app.put(
            '/backplane/fanlevel',
            json={
                'backplane': {'fanLevel': 0.0}
            }
        )
        assert response.status_code == 200
        response = self.app.get('/backplane/fanlevel')
        assert response.json['backplane']['fanLevel'] == 0.0
        response = self.app.put(
            '/backplane/fanlevel',
            json={
                'backplane': {'fanLevel': 1.0}
            }
        )
        assert response.status_code == 200
        response = self.app.get('/backplane/fanlevel')
        assert response.json['backplane']['fanLevel'] == 1.0

    def test_gets_slot_power_state(self):
        response = self.app.get('/backplane/slot/2/power')
        assert response.status_code == 200
        assert response.json['timestamp']
        slot = response.json['backplane']['slot']
        assert slot['id'] == 2
        assert slot['power'] is False
        response = self.app.get('/backplane/slot/3/power')
        assert response.status_code == 200
        assert response.json['timestamp']
        slot = response.json['backplane']['slot']
        assert slot['id'] == 3
        assert slot['power'] is True

    def test_sets_slot_power_state(self):
        response = self.app.get('/backplane/slot/4/power')
        assert response.json['backplane']['slot']['power'] is False
        response = self.app.get('/backplane/slot/5/power')
        assert response.json['backplane']['slot']['power'] is True
        response = self.app.put(
            '/backplane/slot/4/power',
            json={
                'backplane': {'slot': {'id': 4, 'power': True}}
            }
        )
        assert response.status_code == 200
        response = self.app.get('/backplane/slot/4/power')
        assert response.json['backplane']['slot']['power'] is True
        response = self.app.get('/backplane/slot/5/power')
        assert response.json['backplane']['slot']['power'] is True
        response = self.app.put(
            '/backplane/slot/4/power',
            json={
                'backplane': {'slot': {'id': 4, 'power': False}}
            }
        )
        assert response.status_code == 200
        response = self.app.get('/backplane/slot/4/power')
        assert response.json['backplane']['slot']['power'] is False
        response = self.app.get('/backplane/slot/5/power')
        assert response.json['backplane']['slot']['power'] is True
        response = self.app.put(
            '/backplane/slot/5/power',
            json={
                'backplane': {'slot': {'id': 5, 'power': False}}
            }
        )
        assert response.status_code == 200
        response = self.app.get('/backplane/slot/5/power')
        assert response.json['backplane']['slot']['power'] is False
        response = self.app.get('/backplane/slot/4/power')
        assert response.json['backplane']['slot']['power'] is False
        response = self.app.put(
            '/backplane/slot/5/power',
            json={
                'backplane': {'slot': {'id': 5, 'power': True}}
            }
        )
        assert response.status_code == 200
        response = self.app.get('/backplane/slot/5/power')
        assert response.json['backplane']['slot']['power'] is True
        response = self.app.get('/backplane/slot/4/power')
        assert response.json['backplane']['slot']['power'] is False

    def test_get_backplane_status(self):
        response = self.app.get('/backplane/status')
        assert response.status_code == 200
        assert response.json['timestamp']
        backplane = response.json['backplane']
        assert backplane['type'] == 'Long Instrument Crate'
        assert backplane['assembly'] == '810-00039'
        assert backplane['size'] == '2x6L'
        assert backplane['sisn'] == '0000a1b2c3d4'
        assert backplane['comment'] == ''
        assert backplane['inlet_degc'] == 23.3
        assert backplane['outlet_degc'] == 25.5
        assert backplane['fan_volts'] == 5
        assert backplane['fan_level'] == 1.0
        assert backplane['fan_rpm'] == 3500

    def test_get_backplane_slots(self):
        response = self.app.get('/backplane/slots')
        assert response.status_code == 200
        assert response.json['timestamp']
        slots = response.json['backplane']['slots']
        for slot in slots:
            slot = slot['slot']
            assert slot['power'] is True
            assert slot['comment'] == ''
            id = slot['id']
            if id == 3:
                assert slot['name'] == 'OxFocus Mechanism Controller'
                assert slot['assembly'] == '810-00021r1'
                assert slot['size'] == '2L'
                assert slot['sisn'] == '000033333333'
                assert slot['current'] == 0.075
            elif id == 5:
                assert slot['name'] == 'M1 Cell Controller'
                assert slot['assembly'] == '810-00021r1'
                assert slot['size'] == '2L'
                assert slot['sisn'] == '000055555555'
                assert slot['current'] == 0.9
            elif id == 7:
                assert slot['name'] == 'USB Fiber Extender Module'
                assert slot['assembly'] == '810-00095'
                assert slot['size'] == '2L'
                assert slot['sisn'] == '000077777777'
                assert slot['current'] == 0.105
            elif id == 9:
                assert slot['name'] == 'NRES-AGU Mechanism Controller'
                assert slot['assembly'] == '810-00100'
                assert slot['size'] == '2L'
                assert slot['sisn'] == '000099999999'
                assert slot['current'] == 0.2
            elif id == 11:
                assert slot['name'] == 'Archon PSM'
                assert slot['assembly'] == '810-00097'
                assert slot['size'] == '1L'
                assert slot['sisn'] == '0000bbbbbbbb'
                assert slot['current'] == 0.044
            else:
                assert 'bad slot id' == True
