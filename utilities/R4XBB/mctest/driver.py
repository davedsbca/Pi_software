import time

from PY_Motion.main import PMDAxisInterface

from currents import get_run_current, get_hold_current

# constants, determined by hardware
MOTOR_CONTROL_IO_BASE_ADDR = 0x00
MOTOR_STALLGRD_IO_BASE_ADDR = 0x03
MOTOR_STALLGRD_CS_MASK = 0xFFE0
MOTOR_CONFIG_IO_BASE_ADDR = 0x04
MOTOR_CONFIG_VSENSE_BIT = 0x0040
MOTOR_CONFIG_DISABLE_BIT = 0x0080
MOTOR_ENABLE_TIME_SECONDS = 0.3
MOTOR_DISABLE_TIME_SECONDS = 0.1
MOTOR_CURRENT_MAX = 2.298
MOTOR_CURRENT_VSENSE1 = 1.223


microstep_to_register_value_map = {
    1: 0b1000,
    2: 0b0111,
    4: 0b0110,
    8: 0b0101,
    16: 0b0100,
    32: 0b0011,
    64: 0b0010,
    128: 0b0001,
    256: 0b0000,
}


def microsteps_from_register_value(register_value: int) -> int:
    for k, v in microstep_to_register_value_map.items():
        if v == register_value:
            return k
    return 0


def get_microstep_setting(pmd: PMDAxisInterface, motor: int) -> int:
    register_value = pmd.ReadIO(MOTOR_CONTROL_IO_BASE_ADDR + motor * 8)
    return microsteps_from_register_value(register_value & 0x000F)


def set_microstep_setting(pmd: PMDAxisInterface, motor: int, microsteps: int) -> None:
    register_value = pmd.ReadIO(MOTOR_CONTROL_IO_BASE_ADDR + motor * 8)
    register_value = (register_value & 0xFFF0) | microstep_to_register_value_map[microsteps]
    pmd.WriteIO(MOTOR_CONTROL_IO_BASE_ADDR + motor * 8, register_value)


def get_valid_microstep_values() -> list:
    return microstep_to_register_value_map.keys()


def apply_run_current(pmd: PMDAxisInterface, motor: int) -> None:
    config = pmd.ReadIO(MOTOR_CONFIG_IO_BASE_ADDR + 8 * motor)
    run_current = get_run_current(motor)
    if run_current > MOTOR_CURRENT_VSENSE1:
        current_scale = round((run_current / MOTOR_CURRENT_MAX) * 32) - 1
        if config & MOTOR_CONFIG_VSENSE_BIT:
            config &= ~MOTOR_CONFIG_VSENSE_BIT
            pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR + 8 * motor, config)
    else:
        current_scale = round((run_current / MOTOR_CURRENT_VSENSE1) * 32) - 1
        if not config & MOTOR_CONFIG_VSENSE_BIT:
            config |= MOTOR_CONFIG_VSENSE_BIT
            pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR + 8 * motor, config)
    if current_scale < 0:
        current_scale = 0
    stallgrd = pmd.ReadIO(MOTOR_STALLGRD_IO_BASE_ADDR + 8 * motor)
    pmd.WriteIO(MOTOR_STALLGRD_IO_BASE_ADDR + 8 * motor, (stallgrd & MOTOR_STALLGRD_CS_MASK) | current_scale)
    if config & MOTOR_CONFIG_DISABLE_BIT:
        pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR + 8 * motor, config & ~MOTOR_CONFIG_DISABLE_BIT)
    time.sleep(MOTOR_ENABLE_TIME_SECONDS)


def apply_hold_current(pmd: PMDAxisInterface, motor: int) -> None:
    config = pmd.ReadIO(MOTOR_CONFIG_IO_BASE_ADDR + 8 * motor)
    hold_current = get_hold_current(motor)
    if config & MOTOR_CONFIG_VSENSE_BIT:
        current_scale = round((hold_current / MOTOR_CURRENT_VSENSE1) * 32) - 1
    else:
        current_scale = round((hold_current / MOTOR_CURRENT_MAX) * 32) - 1
    if current_scale < 0:
        current_scale = 0
    stallgrd = pmd.ReadIO(MOTOR_STALLGRD_IO_BASE_ADDR + 8 * motor)
    pmd.WriteIO(MOTOR_STALLGRD_IO_BASE_ADDR + 8 * motor, (stallgrd & MOTOR_STALLGRD_CS_MASK) | current_scale)
    if hold_current == 0 and not config & MOTOR_CONFIG_DISABLE_BIT:
        pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR + 8 * motor, config | MOTOR_CONFIG_DISABLE_BIT)
    time.sleep(MOTOR_DISABLE_TIME_SECONDS)
