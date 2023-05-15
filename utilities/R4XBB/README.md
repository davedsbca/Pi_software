# Four-axis Baseboard controller utility scripts

This is a collection of python scripts for exercising the hardware
specific to the Four-axis Baseboard controller board.

## fw0m4/
|file|description|
|---:|---|
|`center_in_next_detent.py`|Causes filterwheel to move to center of the next detent.|
|`change_position.py`|Moves filterwheel to the specified filter position.|
|`filterwheel.py`|Bare bones filterwheel implemention used by other scripts in this directory.  Edit this file to set parameters for the filterwheel under test, e.g., FW_FILTER_POSITIONS, FW_MOTOR_MICROSTEPPING, etc.|
|`fpga.py`|FPGA interface implementation used by other scripts in this directory.|
|`fwtest.py`|Verifies filterwheel can move into each position and then executes the speciifed number of random position changes.|
|`get_position.py`|Shows the current filterwheel filter position.|
|`home.py`|Moves the filterwheel to the home position (position 0)|
|`motor.py`|Stepper motor control implementation used by other scripts in this directory.|
|`move_off_detent.py`|Causes the filterwheel to move half the distance it would normally take to change filter positions.|
|`read_sensors.py`|Displays filterwheel raw position sensor values|
|`read_sht21.py`|Retrieves and displays current temperature and humidity values from filterwheel's SHT21 sensor.|
## fw1m0/
|file|description|
|---:|---|
|`center_in_next_detent.py`|Causes specified filterwheel to move to center of the next detent.|
|`change_fw_position.py`|Moves specified filterwheel to the specified filter position.|
|`change_shutter_position.py`|Moves shutter to the specified shutter position.|
|`filterwheel.py`|Bare bones filterwheel implemention used by other scripts in this directory.|
|`fpga.py`|FPGA interface implementation used by other scripts in this directory.|
|`fwtest.py`|Verifies specified filterwheel can move into each position and then executes the speciifed number of random position changes.|
|`get_fw_position.py`|Shows the specified filterwheel current filter position.|
|`get_shutter_position.py`|Shows the current shutter position.|
|`home_fw.py`|Moves the specified filterwheel to the home position (position 0)|
|`home_shutter.py`|Moves the shutter to its home position|
|`motor.py`|Stepper motor control implementation used by other scripts in this directory.|
|`move_off_detent.py`|Causes the specified filterwheel to move half the distance it would normally take to change filter positions.|
|`read_sensors.py`|Displays specified filterwheel raw position sensor values|
|`read_sht21.py`|Retrieves and displays current temperature and humidity values from the filterwheel's SHT21 sensor.|
|`shutter.py`|Bare bones shutter implemention used by other scripts in this directory.|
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
## nres-agu/
|file|description|
|---:|---|
|`agutest.py`|Verifies AGU wheel can move into each position and then executes the speciifed number of random position changes.|
|`aguwheel.py`|Bare bones AGU wheel implemention used by other scripts in this directory.|
|`center_in_next_detent.py`|Causes AGU wheel to move to center of the next detent.|
|`change_position.py`|Moves AGU wheel to the specified wheel position.|
|`fpga.py`|FPGA interface implementation used by other scripts in this directory.|
|`get_position.py`|Shows the current AGU wheel position.|
|`home.py`|Moves the AGU wheel to the home position (position 0)|
|`motor.py`|Stepper motor control implementation used by other scripts in this directory.|
|`move_off_detent.py`|Causes the AGU wheel to move half the distance it would normally take to change positions.|
|`read_sensors.py`|Displays AGU wheel raw position sensor values|
## oxfocus/
|file|description|
|---:|---|
|`center_in_next_detent.py`|Causes filterwheel to move to center of the next detent.|
|`change_focus_position.py`|Moves focus stage to the specified focus position.|
|`change_fw_position.py`|Moves filterwheel to the specified filter position.|
|`filterwheel.py`|Bare bones filterwheel implemention used by other scripts in this directory.|
|`focus.py`|Bare bones focus implemention used by other scripts in this directory.|
|`focustest.py`|Verifies focus stage can locate the index position and find consistent positive and negative limit offsets.|
|`fpga.py`|FPGA interface implementation used by other scripts in this directory.|
|`fwtest.py`|Verifies filterwheel can move into each position and then executes the speciifed number of random position changes.|
|`get_focus_position.py`|Shows the current focus stage focus position.|
|`get_focus_status.py`|Shows the current focus stage focus position and state of limits.|
|`get_fw_position.py`|Shows the current filterwheel filter position.|
|`home_focus.py`|Moves the focus stage to the home position|
|`home_fw.py`|Moves the filterwheel to the home position (position 0)|
|`motor.py`|Stepper motor control implementation used by other scripts in this directory.|
|`move_off_detent.py`|Causes the filterwheel to move half the distance it would normally take to change filter positions.|
|`read_sensors.py`|Displays filterwheel raw position sensor values|
|`read_sht21.py`|Retrieves and displays current temperature and humidity values from filterwheel's SHT21 sensor.|
|`recover.py`|Moves the filterwheel to the home position (position 0) without the benefit of a detent sensor.|
