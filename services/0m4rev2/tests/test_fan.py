import unittest
from unittest import TestCase
from unittest.mock import Mock, MagicMock, patch, mock_open
import json

from fan import Fan

FAN_CONF = '''
{"fans": [
    {"fan": {
        "id": 0,
        "type": {
            "pins": 4,
            "vdc": 12.0,
            "speed_ctrl": "pwm"
        },
        "settings": {
            "enabled": true,
            "speed_percent": 0
    }}},
    {"fan": {
        "id": 1,
        "type": {
            "pins": 3,
            "vdc": 10.0,
            "speed_ctrl": "reduce_vdc"
        },
        "settings": {
            "enabled": false,
            "speed_percent": 0
    }}},
    {"fan": {
        "id": 2,
        "type": {
            "pins": 2,
            "vdc": 5.0,
            "speed_ctrl": "none"
        },
        "settings": {
            "enabled": false,
            "speed_percent": 0
    }}}
]}
'''


class TestGetFans(TestCase):

    def test_gets_fans(self):
        """
        Test get_fans() gets the fans configured in /lco/etc/fan.conf
        """

        # simulate the fan controller reporting the fan is disabled
        spi = Mock()
        spi.xfer.return_value = [0x00, 0x00, 0x3F]
        with patch('builtins.open', mock_open(read_data=FAN_CONF)) as open_mock:
            fans = Fan.get_fans(spi, MagicMock())
            open_mock.assert_called_with('/lco/etc/fan.conf', 'r')
        assert len(fans) == 3
        assert fans[0].pins == 4
        assert fans[1].pins == 3
        assert fans[2].pins == 2


class TestGetRPM(TestCase):

    def test_gets_rpm(self):
        """
        Test get_rpm() gets the fan's RPM
        """

        # simulate the tac sensor reporting the current speed is 3000 RPM
        spi = Mock()
        spi.xfer.return_value = [0x00, 0x00, 0x03, 0xE8]
        with patch('builtins.open', mock_open(read_data=FAN_CONF)):
            fan = Fan.get_fans(spi, MagicMock())[0]

        assert fan.get_rpm() == 3000


class TestChangeFanSettings(TestCase):

    def test_enables_fan(self):
        """
        Test change_fan_settings() enables a disabled fan
        """

        # simulate the fan controller reporting the fan is disabled
        spi = Mock()
        spi.xfer.return_value = [0x00, 0x00, 0x3F]
        with patch('builtins.open', mock_open(read_data=FAN_CONF)):
            fan = Fan.get_fans(spi, MagicMock())[1]

        fan.change_fan_settings(True, 100)

        assert fan.enabled is True

    def test_disables_fan(self):
        """
        Test change_fan_settings() disables an enabled fan
        """

        # simulate the fan controller reporting the fan is enabled
        spi = Mock()
        spi.xfer.return_value = [0x00, 0x00, 0x00]
        with patch('builtins.open', mock_open(read_data=FAN_CONF)):
            fan = Fan.get_fans(spi, MagicMock())[0]

        fan.change_fan_settings(False, 0)

        assert fan.enabled is False

    def test_changes_speed(self):
        """
        Test change_fan_settings() changes the speed of an enabled fan
        """

        # simulate the fan controller reporting the fan is enabled
        spi = Mock()
        spi.xfer.return_value = [0x00, 0x00, 0x00]
        with patch('builtins.open', mock_open(read_data=FAN_CONF)):
            fan = Fan.get_fans(spi, MagicMock())[0]

        fan.change_fan_settings(True, 33)

        assert fan.speed_percent == 33


TEST_SAVED_CONFIG = {
    'fans': [
        {'fan': {
            'id': 0,
            'type': {
                'pins': 4,
                'vdc': 12.0,
                'speed_ctrl': 'pwm'
            },
            'settings': {
                'enabled': False,
                'speed_percent': 50
        }}},
        {'fan': {
            'id': 1,
            'type': {
                'pins': 3,
                'vdc': 10.0,
                'speed_ctrl': 'reduce_vdc'
            },
            'settings': {
                'enabled': True,
                'speed_percent': 60
        }}},
        {'fan': {
            'id': 2,
            'type': {
                'pins': 2,
                'vdc': 5.0,
                'speed_ctrl': 'none'
            },
            'settings': {
                'enabled': True,
                'speed_percent': 70
        }}}
    ]
}


class TestSaveConfiguration(TestCase):

    def test_saves_configuration(self):
        """
        Test save_configuration() saves the current fan configuration to /lco/etc/fan.conf
        """

        # simulate the fan controller reporting the fan is disabled
        spi = Mock()
        spi.xfer.return_value = [0x00, 0x00, 0x3F]
        with patch('builtins.open', mock_open(read_data=FAN_CONF)):
            fans = Fan.get_fans(spi, MagicMock())

        fans[0].enabled = False
        fans[0].speed_percent = 50
        fans[1].enabled = True
        fans[1].speed_percent = 60
        fans[2].enabled = True
        fans[2].speed_percent = 70

        with patch('builtins.open', mock_open()) as open_mock:
            Fan.save_configuration()
            open_mock.assert_called_with('/lco/etc/fan.conf', 'w')
            config = ''.join((args[0][0] for args in open_mock.return_value.write.call_args_list))
            assert json.loads(config) == TEST_SAVED_CONFIG


if __name__ == '__main__':
    unittest.main()
