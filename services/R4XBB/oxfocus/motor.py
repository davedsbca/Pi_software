import time

from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import PMDAxis

# constants, determined by hardware
MOTOR_CYCLE_TIME_USECS = 256
MOTOR_CONTROL_IO_BASE_ADDR = 0x00
MOTOR_CHOPPER_IO_BASE_ADDR = 0x01
MOTOR_COOLSTEP_IO_BASE_ADDR = 0x02
MOTOR_STALLGRD_IO_BASE_ADDR = 0x03
MOTOR_STALLGRD_CS_MASK = 0xFFE0
MOTOR_CONFIG_IO_BASE_ADDR = 0x04
MOTOR_CONFIG_VSENSE_BIT = 0x0040
MOTOR_CONFIG_DISABLE_BIT = 0x0080
MOTOR_ENCODER_IO_BASE_ADDR = 0x07
MOTOR_ENABLE_TIME_SECS = 0.3   # time to wait after setting drive current before moving
MOTOR_CURRENT_MIN = 0.0382
MOTOR_CURRENT_MAX = 2.092
MOTOR_CURRENT_VSENSE1 = 1.223


class Microstepping:
    """Represents a motor microstepping setting

    :param int step: motor microsteps per step
    """

    # maps microsteps to motor driver register value
    _steps = {
        1:   0b1000,
        2:   0b0111,
        4:   0b0110,
        8:   0b0101,
        16:  0b0100,
        32:  0b0011,
        64:  0b0010,
        128: 0b0001,
        256: 0b0000,
    }

    def __init__(self, step: int):
        self._value = Microstepping._steps[step]
        self._step = step

    @property
    def step(self):
        """Returns microsteps"""
        return self._step

    @property
    def value(self):
        """Returns motor driver register value"""
        return self._value


class Motor:
    """Represents a stepper motor
    """

    def __init__(
            self, pmd: PMDAxisInterface, axis: PMDAxis,
            drive_current: float, hold_current: float, microstepping: int
    ):
        self._pmd = pmd
        self.axis = axis
        self._drive_current = drive_current
        self._hold_current = hold_current
        self._microstepping = microstepping
        motor_address_offset = 8 * axis.value
        pmd.WriteIO(MOTOR_CONTROL_IO_BASE_ADDR + motor_address_offset, Microstepping(microstepping).value)
        pmd.WriteIO(MOTOR_CHOPPER_IO_BASE_ADDR + motor_address_offset, 0x8264)
        pmd.WriteIO(MOTOR_COOLSTEP_IO_BASE_ADDR + motor_address_offset, 0)
        pmd.WriteIO(MOTOR_STALLGRD_IO_BASE_ADDR + motor_address_offset, 0x0200)
        pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR + motor_address_offset, 0x81CF)
        self.hold_position()

    def _set_current(self, current: float) -> None:
        """Sets motor's drive current

        :param current: motor drive current in amps
        """
        if current < MOTOR_CURRENT_MIN or current > MOTOR_CURRENT_MAX:
            raise ValueError(
                    f'current = {current} out of range [{MOTOR_CURRENT_MIN} - {MOTOR_CURRENT_MAX}]'
                  )
        pmd = self._pmd
        motor_address_offset = 8 * self.axis.value
        address = MOTOR_CONFIG_IO_BASE_ADDR + motor_address_offset
        config = pmd.ReadIO(address)
        if current > MOTOR_CURRENT_VSENSE1:
            current_scale = round((current / MOTOR_CURRENT_MAX) * 32) - 1
            if config & MOTOR_CONFIG_VSENSE_BIT:
                config &= ~MOTOR_CONFIG_VSENSE_BIT
                pmd.WriteIO(address, config)
        else:
            current_scale = round((current / MOTOR_CURRENT_VSENSE1) * 32) - 1
            if not config & MOTOR_CONFIG_VSENSE_BIT:
                config |= MOTOR_CONFIG_VSENSE_BIT
                pmd.WriteIO(address, config)
        if current_scale < 0:
            current_scale = 0
        address = MOTOR_STALLGRD_IO_BASE_ADDR + motor_address_offset
        stallgrd = pmd.ReadIO(address)
        pmd.WriteIO(address, (stallgrd & MOTOR_STALLGRD_CS_MASK) | current_scale)

    def _enable(self, enable: bool) -> None:
        """Controls power to a motor

        :param enable: True to provide power to motor, False to cut power to motor
        """
        pmd = self._pmd
        address = MOTOR_CONFIG_IO_BASE_ADDR + 8 * self.axis.value
        config = pmd.ReadIO(address)
        config = config & ~MOTOR_CONFIG_DISABLE_BIT if enable else config | MOTOR_CONFIG_DISABLE_BIT
        pmd.WriteIO(address, config)
        if enable:
            time.sleep(MOTOR_ENABLE_TIME_SECS) # minimum time required to allow motor to fully energize

    def enable_encoder(self) -> None:
        self._pmd.WriteIO(MOTOR_ENCODER_IO_BASE_ADDR + 8 * self.axis.value, 0)

    def disable_encoder(self) -> None:
        self._pmd.WriteIO(MOTOR_ENCODER_IO_BASE_ADDR + 8 * self.axis.value, 1)

    def get_position(self) -> int:
        """Retrieves current physical step position of motor

        :return: current physical step position of motor in full steps
        """
        microstepping = self._microstepping
        position = self._pmd.GetActualPosition(self.axis)
        if microstepping == 1:
            return position
        elif position < 0:
            return int((position - microstepping / 2) // microstepping)
        return int((position + microstepping / 2) // microstepping)

    def set_position(self, position: int) -> None:
        """Sets current physical step position value of motor

        :param position: physical step position of motor in full steps
        """
        self._pmd.SetActualPosition(self.axis, round(position * self._microstepping))


    def move_to_position(self, position: int) -> None:
        """Moves motor to the specified full step position

        :param position: target physical step position of motor in full steps
        """
        self._set_current(self._drive_current)
        self._enable(True)
        axis = self.axis
        pmd = self._pmd
        pmd.SetPosition(axis, position * self._microstepping)
        pmd.Update(axis)

    def hold_position(self) -> None:
        """Applies hold_current to motor or disables power to motor as appropriate
        """
        hold_current = self._hold_current
        if hold_current == 0.0:
            self._set_current(MOTOR_CURRENT_MIN)
            self._enable(False)
        else:
            self._set_current(hold_current)

    def power_down(self) -> None:
        """Reduces hold current to minimum and disables power to motor
        """
        self._set_current(MOTOR_CURRENT_MIN)
        self._enable(False)
