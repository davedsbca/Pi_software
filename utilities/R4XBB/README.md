# Four-axis Baseboard controller utility scripts

This is a collection of python scripts for exercising the hardware
specific to the Four-axis Baseboard controller board.

## fwtest/
|file|description|
|---:|---|
|`center_in_next_detent.py`|Causes filterweel to move to center of the next detent.|
|`change_position.py`|Moves filterwheel to the specified filter position.|
|`filterwheel.py`|Bare bones filterwheel implemention used by other scripts in this directory.  Edit this file to set parameters for the filterwheel under test, e.g., FW_FILTER_POSITIONS, MOTOR_MICROSTEPPING, etc.|
|`fwtest.py`|Verifies filterwheel can move into each position and then executes the speciifed number of random position changes.|
|`get_position.py`|Shows the current filterwheel filter position.|
|`home.py`|Moves the filterwheel to the home position (position 0)|
|`move_off_detent.py`|Causes the filterwheel to move half the distance it would normally take to change filter positions.|
|`read_sensors.py`|Displays filterwheel raw position sensor values|
|`read_sht21.py`|Retrieves and displays current temperature and humidity values from filterwheel's SHT21 sensor.|
## mctest/
|file|description|
|---:|---|
|`confaxis.py`|Shows or configures PMD motor axis properties.|
|`currents.conf`|Configuration file for maintaining motor drive and hold current settings.|
|`currents.py`|Support methods for maintaining motor drive and hold current settings.  Used by other scripts in this directory.|
|`initmd.py`|Initializes motor driver registers to reasonable default values.|
|`mcversion.py`|Displays information about the motion conroller.  Use this to test basic communicaton with the motion controller.|
|`mdinfo.py`|Dumps and decodes contents of all motor driver registers.|
|`microstepping.py`|Support methods for getting and setting motor microstepping.  Used by other scripts in this directory.|
|`moveaxis.py`|Utility for moving PMD motor axes.|
|`PMDReadIO.py`|Reads a value from the motion controller's user-defined I/O address space.|
|`PMDWriteIO.py`|Writes a value to the motion controller's user-defined I/O address space.|
|`reset_pmd.py`|Resets the motion controller.|
|`showaxis.py`|Shows PMD motor axis state.|
|`state.py`|Support methods for showing PMD motor axis state.  Used by other scripts in this directory.|
