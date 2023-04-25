# Four-axis Baseboard controller utility scripts

This is a collection of python scripts for exercising the hardware
specific to the Four-axis Baseboard controller board.

## agutest/
|file|description|
|---:|---|
|`center_in_next_detent.py`|Causes AGU wheel to move to center of the next detent.|
|`change_position.py`|Moves AGU wheel to the specified wheel position.|
|`filterwheel.py`|Bare bones AGU wheel implemention used by other scripts in this directory.|
|`agutest.py`|Verifies AGU wheel can move into each position and then executes the speciifed number of random position changes.|
|`get_position.py`|Shows the current AGU wheel position.|
|`home.py`|Moves the AGU wheel to the home position (position 0)|
|`motor.py`|Stepper motor control implementation used by other scripts in this directory.|
|`move_off_detent.py`|Causes the AGU wheel to move half the distance it would normally take to change positions.|
|`read_sensors.py`|Displays AGU wheel raw position sensor values|
## focustest/
|file|description|
|---:|---|
|`change_position.py`|Moves focus stage to the specified focus position.|
|`focus.py`|Bare bones focus implemention used by other scripts in this directory.  Edit this file to set parameters for the focus stage under test, e.g., FOCUS_STAGE_LENGTH_MM, FOCUS_MOTOR_MICROSTEPPING, etc.|
|`focustest.py`|Verifies focus stage can locate the index position and find consistent positive and negative limit offsets.|
|`get_position.py`|Shows the current focus stage focus position.|
|`home.py`|Moves the focus stage to the home position|
|`motor.py`|Stepper motor control implementation used by other scripts in this directory.|
## fwtest/
|file|description|
|---:|---|
|`center_in_next_detent.py`|Causes filterwheel to move to center of the next detent.|
|`change_position.py`|Moves filterwheel to the specified filter position.|
|`filterwheel.py`|Bare bones filterwheel implemention used by other scripts in this directory.  Edit this file to set parameters for the filterwheel under test, e.g., FW_FILTER_POSITIONS, FW_MOTOR_MICROSTEPPING, etc.|
|`fwtest.py`|Verifies filterwheel can move into each position and then executes the speciifed number of random position changes.|
|`get_position.py`|Shows the current filterwheel filter position.|
|`home.py`|Moves the filterwheel to the home position (position 0)|
|`motor.py`|Stepper motor control implementation used by other scripts in this directory.|
|`move_off_detent.py`|Causes the filterwheel to move half the distance it would normally take to change filter positions.|
|`read_sensors.py`|Displays filterwheel raw position sensor values|
|`read_sht21.py`|Retrieves and displays current temperature and humidity values from filterwheel's SHT21 sensor.|
## mctest/
|file|description|
|---:|---|
|`confaxis.py`|Shows or configures PMD motor axis properties.|
|`currents.conf`|Configuration file for maintaining motor drive and hold current settings.|
|`currents.py`|Support methods for maintaining motor drive and hold current settings.  Used by other scripts in this directory.|
|`driver.py`|Motor driver control interface.  Used by other scripts in this directory.|
|`initmd.py`|Initializes motor driver registers to reasonable default values.|
|`mcversion.py`|Displays information about the motion conroller.  Use this to test basic communicaton with the motion controller.|
|`mdinfo.py`|Dumps and decodes contents of all motor driver registers.|
|`moveaxis.py`|Utility for moving PMD motor axes.|
|`oxfocus.conf`|PMD motor axis configuration for an Auxiliary Focus controller.  For use with confaxis.py.|
|`PMDReadIO.py`|Reads a value from the motion controller's user-defined I/O address space.|
|`PMDWriteIO.py`|Writes a value to the motion controller's user-defined I/O address space.|
|`reset_pmd.py`|Resets the motion controller.|
|`showaxis.py`|Shows PMD motor axis state.|
|`state.py`|Support methods for showing PMD motor axis state.  Used by other scripts in this directory.|
