# Pi Board utility scripts

This is a collection of python scripts for exercising the various hardware
interfaces on the Pi board.

Library dependencies are in `requirements.txt`.

It is recommended that you shut down any Pi board specific services that may
be running before attempting to use the scripts. There is no provision to prevent
simultaneous access to the SPI or serial buses or change to hardware registers
between scripts and services.

## adctest/
|file|description|
|---:|---|
|`adcdump.py`| Dumps raw ADC readings to stdout.|
|`adcqual.py`| Reads from an ADC for a specified interval and displays a histogram of the values read.  Optionally saves readings and frequency counts to a file for further analysis.|
|`adcrange.py`| Reads ADCs indefintely until stopped, on exit displays range of values observed.|
|`get_adc_gain.py`| Shows current ADC gain setting.|
|`set_adc_gain.py`| Changes ADC gain setting.|
|`set_adc_rate.py`| Changes ADC sample rate.|
## fantest/
|file|description|
|---:|---|
|`get_fan_pwm.py`|Shows current fan PWM setting.|
|`get_fan_tac.py`|Shows current fan TAC sensor reading and speed in RPM.|
|`get_fan_vdc.py`|Shows current fan voltage setting.|
|`set_fan_pwm.py`|Changes fan PWM setting.|
|`set_fan_vdc.py`|Changes fan voltage setting.|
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
## htrtest/
|file|description|
|---:|---|
|`get_htr_state.py`|Shows current heater power setting. (ON or OFF)|
|`set_htr_state.py`|Changes heater power setting.|
## mctest/
|file|description|
|---:|---|
|`confaxis.py`|Shows or configures PMD motor axis properties.|
|`currents.conf`|Configuration file for maintaining motor drive and hold current settings.|
|`currents.py`|Support methods for maintaining motor drive and hold current settings.  Used by other scripts in this directory.|
|`mcversion.py`|Displays information about the motion conroller.  Use this to test basic communicaton with the motion controller.|
|`microstepping.py`|Support methods for getting and setting motor microstepping.  Used by other scripts in this directory.|
|`moveaxis.py`|Utility for moving PMD motor axes.|
|`PMDReadIO.py`|Reads a value from the motion controller's user-defined I/O address space.|
|`PMDWriteIO.py`|Writes a value to the motion controller's user-defined I/O address space.|
|`reset_pmd.py`|Resets the motion controller.|
|`showaxis.py`|Shows PMD motor axis state.|
|`state.py`|Support methods for showing PMD motor axis state.  Used by other scripts in this directory.|
## programfpga/
|file|description|
|---:|---|
|`find_fpga.py`|Shows type of FPGA based on its device ID|
|`pifglobs.py`|Lattice MachXO2 FPGA Programming Interface global variables.  Used by other scripts in this directory.|
|`programfpga.py`|Flashes the FPGA with the specified firmware file.|
|`verifyfpga.py`|Compares the FPGA's flash memory with the contents of the specified firmware file.|
|`xo2pif.py`|Lattice MachXO2 FPGA Programming Interface implementation.  Used by other scripts in this directory.|
## spitest/
|file|description|
|---:|---|
|`spitest.py`|Tests basic communication with the FPGA over the SPI bus.|

