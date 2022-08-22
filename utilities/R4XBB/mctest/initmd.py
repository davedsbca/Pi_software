import sys

from PY_Motion.main import PMDAxisInterface


def show_usage():
    print('usage: initmd <motor>')
    print('  where motor = 0 - 3')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

motor = int(sys.argv[1], 0)
if motor < 0 or motor > 3:
    show_usage()
    sys.exit()

# constants, determined by hardware
MOTOR_CONTROL_IO_BASE_ADDR = 0x00
MOTOR_CHOPPER_IO_BASE_ADDR = 0x01
MOTOR_COOLSTEP_IO_BASE_ADDR = 0x02
MOTOR_STALLGRD_IO_BASE_ADDR = 0x03
MOTOR_CONFIG_IO_BASE_ADDR = 0x04

pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)
pmd.WriteIO(MOTOR_CONTROL_IO_BASE_ADDR + 8 * motor, 0)
pmd.WriteIO(MOTOR_CHOPPER_IO_BASE_ADDR + 8 * motor, 0x8264)
pmd.WriteIO(MOTOR_COOLSTEP_IO_BASE_ADDR + 8 * motor, 0)
pmd.WriteIO(MOTOR_STALLGRD_IO_BASE_ADDR + 8 * motor, 0x0210)
pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR + 8 * motor, 0x818F)
