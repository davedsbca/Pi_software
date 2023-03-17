# Backplane utility scripts

This is a collection of python scripts for exercising the hardware
specific to the crate backplane controller board.

|file|description|
|---:|---|
|`get_cards_present.py`|Shows which slots have the ~CARD_PRESENT line asserted|
|`get_currents.py`|Shows current draw in amps at each slot|
|`get_fan_speed.py`|Shows present fan speed in RPM|
|`get_ssns.py`|Shows silicon serial number of backplane and module in each occupied slot|
|`get_temps.py`|Shows present inlet and outlet temperatures|
|'power_off.py'|Toggles power of designated slot off|
|`power_on.py`|Toggles power of designated slot on|
|`read_eeprom.py`|Saves contents of backplane or designated slot module EEPROM to a file|
|'set_fan_dac.py`|Sets fan speed control line to specified voltage|
|`write_eeprom.py`|Writes contents of specified file to backplane or designated slot EEPROM|
