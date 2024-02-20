# Pi Board utility scripts

This is a collection of python scripts for exercising the various hardware
interfaces on the Pi board.

Library dependencies are in `requirements.txt`.

It is recommended that you shut down any Pi board specific services that may
be running before attempting to use the scripts. There is no provision to prevent
simultaneous access to the SPI or serial buses or change to hardware registers
between scripts and services.

## 0m4rev2/
Prototype 0.4m controller specific scripts
## backplane/
Backplane specific scripts
## fwptr/
PTR FW50 controller specific scripts
## M2`/
1.0m Secondary Mirror controller specific scripts
## programfpga/
|file|description|
|---:|---|
|`find_fpga.py`|Shows type of FPGA based on its device ID|
|`pifglobs.py`|Lattice MachXO2 FPGA Programming Interface global variables.  Used by other scripts in this directory.|
|`programfpga.py`|Flashes the FPGA with the specified firmware file.|
|`verifyfpga.py`|Compares the FPGA's flash memory with the contents of the specified firmware file.|
|`xo2pif.py`|Lattice MachXO2 FPGA Programming Interface implementation.  Used by other scripts in this directory.|
## R4XBB/
Four-axis Baseboard controller specific scripts
## spitest/
|file|description|
|---:|---|
|`spitest.py`|Tests basic communication with the FPGA over the SPI bus.|

