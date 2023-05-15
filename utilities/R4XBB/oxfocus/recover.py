import sys
import time
from fpga import FPGAInterface
from motor import Motor
from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *
from filterwheel import (
    FW_MOTOR_DRIVE_CURRENT_AMPS, FW_MOTOR_HOLD_CURRENT_AMPS, FW_MOTOR_MICROSTEPPING,
    FW_FILTER_POSITIONS, FW_STEPS_PER_REV,
    FW_VELOCITY_RAW_VALUE, FW_ACCELERATION_RAW_VALUE
)

FW_STEPS_PER_POSITION = FW_STEPS_PER_REV / FW_FILTER_POSITIONS
SPI_COMMAND_READ_FW_POSITION = bytes(b'\x62\x00\x00')

def get_filter_position() -> int:
    position = fpga.xfer(SPI_COMMAND_READ_FW_POSITION)[2]
    if FW_FILTER_POSITIONS > position >= 1:
        return position
    elif position == 0x0F:
        return 0
    if position == 0:
        return -1
    return position

fpga = FPGAInterface()
pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)
axis = PMDAxis(1)
motor = Motor(pmd, axis, FW_MOTOR_DRIVE_CURRENT_AMPS, FW_MOTOR_HOLD_CURRENT_AMPS, FW_MOTOR_MICROSTEPPING)

position = get_filter_position()
print(position)

if position == 0:
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
    pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
    motor.move_to_position(motor.get_position() + round(9 * FW_STEPS_PER_POSITION))
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(0.25)

position = get_filter_position()
print(position)

if position == 0:
    print('wheel is not moving...aborted')
    sys.exit()

motor_position = motor.get_position()
attempts_left = round(FW_STEPS_PER_REV / 30)
while position != 9 and attempts_left:
    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
    pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
    motor_position += 30
    motor.move_to_position(motor_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.01)
        status = pmd.GetActivityStatus(axis)
    time.sleep(0.02)
    position = get_filter_position()
    print(position)
    attempts_left -= 1

if attempts_left == 0:
    print('not finding position 9...aborted')
    sys.exit()

found_zero = False
zero_positions = []
last_position = position
consecutive_values = 0
motor_position = motor.get_position()
attempts_left = round(FW_STEPS_PER_POSITION * 2)

while attempts_left:

    if position == last_position:
        consecutive_values += 1
    else:
        last_position = position
        consecutive_values = 1

    if found_zero:
        if position != 0:
            break;
        else:
            zero_positions.append(motor_position)
            print(f'motor_position = {motor_position}')
    else:
        if position == 0:
            zero_positions.append(motor_position)
            print(f'motor_position = {motor_position}')
            if consecutive_values > 9:
                found_zero = True
                attempts_left = round(FW_STEPS_PER_POSITION) - consecutive_values
        else:
            if len(zero_positions):
                zero_positions.clear()
                print('cleared motor positions')

    pmd.ResetEventStatus(axis, PMDEventStatus(0))
    pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
    pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
    motor_position += 1
    motor.move_to_position(motor_position)
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.01)
        status = pmd.GetActivityStatus(axis)
    time.sleep(0.02)
    position = get_filter_position()
    print(position)
    attempts_left -= 1

if attempts_left == 0:
    motor.hold_position()
    print('unable to recover home position')
    sys.exit()

motor_position = zero_positions[len(zero_positions) // 2]
print(f'moving to motor position {motor_position}')
pmd.ResetEventStatus(axis, PMDEventStatus(0))
pmd.SetAcceleration(axis, FW_ACCELERATION_RAW_VALUE)
pmd.SetVelocity(axis, FW_VELOCITY_RAW_VALUE)
motor.move_to_position(motor_position)
status = pmd.GetActivityStatus(axis)
while status.in_motion:
    time.sleep(0.1)
    status = pmd.GetActivityStatus(axis)
time.sleep(0.25)
motor.hold_position()
time.sleep(0.5)
pmd.SetPosition(axis, 0)
pmd.ClearPositionError(axis)
