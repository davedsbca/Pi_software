from PY_Motion.main import PMDAxisInterface

MOTOR_USTEP_IO_BASE_ADDR = 0x01

microstep_to_register_value_map = {
    2: 0b1111,
    4: 0b1110,
    8: 0b1101,
    16: 0b1100,
    32: 0b1011,
    64: 0b1010,
    128: 0b1001,
    256: 0b1000,
    5: 0b0111,
    10: 0b0110,
    25: 0b0101,
    50: 0b0100,
    125: 0b0011,
    250: 0b0010,
    1: 0b0001,
    180: 0b0000
}


def microsteps_from_register_value(register_value: int) -> int:
    for k, v in microstep_to_register_value_map.items():
        if v == register_value:
            return k
    return 0


def get_microstep_setting(pmd: PMDAxisInterface, motor: int) -> int:
    register_value = pmd.ReadIO(MOTOR_USTEP_IO_BASE_ADDR + motor * 4)
    return microsteps_from_register_value(register_value)


def set_microstep_setting(pmd: PMDAxisInterface, motor: int, microsteps: int) -> None:
    register_value = microstep_to_register_value_map[microsteps]
    pmd.WriteIO(MOTOR_USTEP_IO_BASE_ADDR + motor * 4, register_value)


def get_valid_microstep_values() -> list:
    return microstep_to_register_value_map.keys()

