from PY_Motion.main import PMDAxisInterface

# constants, determined by hardware
MOTOR_CHOPPER_IO_BASE_ADDR = 0x01
MOTOR_STALLGRD_IO_BASE_ADDR = 0x03
MOTOR_CONFIG_IO_BASE_ADDR = 0x04

pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA0', 115200)
pmd.WriteIO(MOTOR_CHOPPER_IO_BASE_ADDR, 0x8264)
pmd.WriteIO(MOTOR_STALLGRD_IO_BASE_ADDR, 0x0210)
pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR, 0x818F)
