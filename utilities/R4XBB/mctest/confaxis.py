import json
import os
import sys
from typing import Callable, Optional

from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *

from currents import get_run_current, set_run_current, get_hold_current, set_hold_current
from driver import MOTOR_CURRENT_MAX, get_microstep_setting, set_microstep_setting, get_valid_microstep_values

# constants, universal
USECS_PER_SEC = 1000000.0

# constants, determined by hardware
CYCLE_TIME_USECS = 256


pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)


def show_usage() -> int:
    print('''Show or configure PMD axis motor properties
Usage: confaxis [<axis> [<property> [<value> | --help]] | load [<filename>]| save [<filename>]| --help ]

Examples:

  confaxis 0
  Shows all properties of axis 0

  confaxis 1 Velocity
  Displays the value of the Velocity property on axis 1

  confaxis 2 Microstepping 256
  Sets the value of the Microstepping property on axis 2

  confaxis 3 EncoderSource --help
  Lists all the possible legal values for the EncoderSource property on axis 3

  confaxis load m2.conf
  Load configuration from file m2.conf
    ''')
    return os.EX_OK


def bad_param(msg: str, usage: Callable = None) -> int:
    print(msg, file=sys.stderr)
    if usage:
        usage()
    return os.EX_USAGE


def software_bug() -> int:
    print('general failure - software bug', file=sys.stderr)
    return os.EX_SOFTWARE


def show_values_of(all_values: dict, property: str) -> int:
    print(f'Valid values for {property} are:')
    for i in all_values.keys():
        print(f'    {i}')
    print('')
    return os.EX_OK


def which_bit(value: int) -> int:
    bit = -1
    while value:
        value >>= 1
        bit += 1
    return bit


allProperties = [
    'RunCurrent',
    'HoldCurrent',
    'Microstepping',
    'EncoderSource',
    'CountsPerRev',
    'StepsPerRev',
    'PositionUnits',
    'SignalSense',
    'ActualPosition',
    'ProfileMode',
    'Velocity',
    'Acceleration',
    'Jerk',
    'LimitsEnabled',
    'MaxPositionError'
]

##################################################################
# run current

current_name = ''


def show_CurrentValues() -> int:
    print(f'Valid values for {current_name} are:')
    print(f'    0 - {MOTOR_CURRENT_MAX:5.3f} (amps)\n')
    return os.EX_OK


def check_CurrentValue(value: str) -> Optional[float]:
    try:
        current = float(value)
    except ValueError:
        return None
    if current < 0.0 or current > MOTOR_CURRENT_MAX:
        return None
    return current


def get_RunCurrent(axis_id: int) -> float:
    return get_run_current(axis_id)


def print_RunCurrent(axis_id: int) -> None:
    print(f'  RunCurrent {get_RunCurrent(axis_id):5.3f}')


def set_RunCurrent(axis_id: int, value: str) -> int:
    global current_name
    current_name = 'RunCurrent'
    if value == '--help':
        return show_CurrentValues()
    run_current = check_CurrentValue(value)
    if run_current is None:
        return bad_param('bad property value', show_CurrentValues)
    set_run_current(axis_id, run_current)
    print_RunCurrent(axis_id)
    return os.EX_OK


##################################################################
# hold current

def get_HoldCurrent(axis_id: int) -> float:
    return get_hold_current(axis_id)


def print_HoldCurrent(axis_id: int) -> None:
    print(f'  HoldCurrent {get_HoldCurrent(axis_id):5.3f}')


def set_HoldCurrent(axis_id: int, value: str) -> int:
    global current_name
    current_name = 'HoldCurrent'
    if value == '--help':
        return show_CurrentValues()
    hold_current = check_CurrentValue(value)
    if hold_current is None:
        return bad_param('bad property value', show_CurrentValues)
    set_hold_current(axis_id, hold_current)
    print_HoldCurrent(axis_id)
    return os.EX_OK


##################################################################
# microstepping

def show_Microsteppings() -> int:
    print('Valid values for Microstepping are:')
    valid_microsteppings = get_valid_microstep_values()
    count = 0
    for i in valid_microsteppings:
        if count == 0:
            print(f'    {i}', end='')
        elif count % 8 == 0:
            print(f'\n    {i}', end='')
        else:
            print(f', {i}', end='')
        count += 1
    print('\n')
    return os.EX_OK


def check_Microstepping(value: str) -> Optional[int]:
    try:
        microstepping = int(value)
    except ValueError:
        return None
    if microstepping not in get_valid_microstep_values():
        return None
    return microstepping


def get_Microstepping(axis_id: int) -> int:
    return get_microstep_setting(pmd, axis_id)


def print_Microstepping(axis_id: int) -> None:
    print(f'  Microstepping {get_Microstepping(axis_id)}')


def set_Microstepping(axis_id: int, value: str) -> int:
    if value == '--help':
        return show_Microsteppings()
    microstepping = check_Microstepping(value)
    if microstepping is None:
        return bad_param('bad property value', show_Microsteppings)
    set_microstep_setting(pmd, axis_id, microstepping)
    print_Microstepping(axis_id)
    return os.EX_OK


##################################################################
# encoder source

allEncoderSources = {
    'Incremental':       PMDEncoderSource.INCREMENTAL,
    'Parallel':          PMDEncoderSource.PARALLEL,
    'None':              PMDEncoderSource.NONE,
    'Loopback':          PMDEncoderSource.LOOPBACK,
    'PulseAndDirection': PMDEncoderSource.PULSE_AND_DIRECTION,
    'Parallel32':        PMDEncoderSource.PARALLEL_32BIT
}


def show_EncoderSources() -> int:
    return show_values_of(allEncoderSources, 'EncoderSource')


def check_EncoderSource(value: str) -> Optional[str]:
    return value if value in allEncoderSources.keys() else None


def get_EncoderSource(axis_id: int) -> str:
    encoder_source = pmd.GetEncoderSource(PMDAxis(axis_id))
    for k,v in allEncoderSources.items():
        if v == encoder_source:
            return k
    return 'unknown'


def print_EncoderSource(axis_id: int) -> None:
    print(f'  EncoderSource {get_EncoderSource(axis_id)}')


def set_EncoderSource(axis_id: int, value: str) -> int:
    if value == '--help':
        return show_EncoderSources()
    encoder_source = check_EncoderSource(value)
    if encoder_source is None:
        return bad_param('bad property value', show_EncoderSources)
    pmd.SetEncoderSource(PMDAxis(axis_id), allEncoderSources[encoder_source])
    print_EncoderSource(axis_id)
    return os.EX_OK


##################################################################
# counts per rev

def show_CountsPerRevValues() -> int:
    print('Valid values for CountsPerRev are:')
    print('    1 - 65535')
    return os.EX_OK


def check_CountsPerRev(value: str) -> Optional[int]:
    try:
        counts = int(value)
    except ValueError:
        return None
    if counts < 1 or counts > 65535:
        return None
    return counts


def get_CountsPerRev(axis_id: int) -> int:
    counts, steps = pmd.GetEncoderToStepRatio(PMDAxis(axis_id))
    return counts


def print_CountsPerRev(axis_id: int) -> None:
    print(f'  CountsPerRev {get_CountsPerRev(axis_id)}')


def set_CountsPerRev(axis_id: int, value: str) -> int:
    if value == '--help':
        return show_CountsPerRevValues()
    counts = check_CountsPerRev(value)
    if counts is None:
        return bad_param('bad property value', show_CountsPerRevValues)
    _, steps = pmd.GetEncoderToStepRatio(PMDAxis(axis_id))
    pmd.SetEncoderToStepRatio(PMDAxis(axis_id), counts, steps)
    print_CountsPerRev(axis_id)
    return os.EX_OK


##################################################################
# steps per rev

def show_StepsPerRevValues() -> int:
    print('Valid values for StepsPerRev are:')
    print('    1 - 65535')
    return os.EX_OK


def check_StepsPerRev(value: str) -> Optional[int]:
    try:
        steps = int(value)
    except ValueError:
        return None
    if steps < 1 or steps > 65535:
        return None
    return steps


def get_StepsPerRev(axis_id: int) -> int:
    counts, steps = pmd.GetEncoderToStepRatio(PMDAxis(axis_id))
    return steps


def print_StepsPerRev(axis_id: int) -> None:
    print(f'  StepsPerRev {get_StepsPerRev(axis_id)}')


def set_StepsPerRev(axis_id: int, value: str) -> int:
    if value == '--help':
        return show_StepsPerRevValues()
    steps = check_StepsPerRev(value)
    if steps is None:
        return bad_param('bad property value', show_StepsPerRevValues)
    counts, _ = pmd.GetEncoderToStepRatio(PMDAxis(axis_id))
    pmd.SetEncoderToStepRatio(PMDAxis(axis_id), counts, steps)
    print_StepsPerRev(axis_id)
    return os.EX_OK


##################################################################
# position units

allPositionUnits = {
    'Counts': PMDPositionUnits.COUNTS,
    'Steps':  PMDPositionUnits.STEPS
}


def show_PositionUnits() -> int:
    return show_values_of(allPositionUnits, 'PositionUnits')


def check_PositionUnits(value: str) -> Optional[str]:
    return value if value in allPositionUnits.keys() else None


def get_PositionUnits(axis_id: int) -> str:
    position_units = pmd.GetActualPositionUnits(PMDAxis(axis_id))
    for k, v in allPositionUnits.items():
        if v == position_units:
            return k
    return 'unknown'


def print_PositionUnits(axis_id: int) -> None:
    print(f'  PositionUnits {get_PositionUnits(axis_id)}')


def set_PositionUnits(axis_id: int, value: str) -> int:
    if value == '--help':
        return show_PositionUnits()
    position_units = check_PositionUnits(value)
    if position_units is None:
        return bad_param('bad property value', show_PositionUnits)
    pmd.SetActualPositionUnits(PMDAxis(axis_id), allPositionUnits[position_units])
    print_PositionUnits(axis_id)
    return os.EX_OK


##################################################################
# signal sense

allSignalSenseBits = {
    'MOTOR_DIRECTION': PMDSignalSense.MOTOR_DIRECTION,
    'STEP_OUTPUT':     PMDSignalSense.STEP_OUTPUT,
    'AXIS_OUT':        PMDSignalSense.AXIS_OUT,
    'HALL_C':          PMDSignalSense.HALL_C,
    'HALL_B':          PMDSignalSense.HALL_B,
    'HALL_A':          PMDSignalSense.HALL_A,
    'AXIS_IN':         PMDSignalSense.AXIS_IN,
    'NEGATIVE_LIMIT':  PMDSignalSense.NEGATIVE_LIMIT,
    'POSITIVE_LIMIT':  PMDSignalSense.POSITIVE_LIMIT,
    'HOME':            PMDSignalSense.HOME,
    'ENCODER_INDEX':   PMDSignalSense.ENCODER_INDEX,
    'ENCODER_B':       PMDSignalSense.ENCODER_B,
    'ENCODER_A':       PMDSignalSense.ENCODER_A
}


def show_SignalSenseValues() -> int:
    print('Valid values for SignalSense are:')
    print('    0x0 - 0xffff')
    for k, v in allSignalSenseBits.items():
        print(f'    <+|->{k:15}    // bit {which_bit(v.value)}')
    print('''
  Use a hex value to set all bits at once, or prefix a bit
  name with '+' or '-' to set or clear that bit.

  Bits 13-15 are reserved and should be preserved.
    ''')
    return os.EX_OK


def check_SignalSense(value: str) -> Optional[int]:
    try:
        signal_sense = int(value, 16)
    except ValueError:
        return None
    if signal_sense < 0 or signal_sense > 0xffff:
        return None
    try:
        pmd_signal_sense = PMDSignalSense(signal_sense)
    except ValueError:
        return None
    return signal_sense


def get_SignalSense(axis_id: int) -> str:
    signal_sense = pmd.GetSignalSense(PMDAxis(axis_id))
    return f'0x{signal_sense.value:04x}'


def print_SignalSense(axis_id: int) -> None:
    signal_sense = pmd.GetSignalSense(PMDAxis(axis_id))
    print(f'  SignalSense 0x{signal_sense.value:04x}', end='')
    if signal_sense != 0:
        print(' =', end='')
        for k, v in allSignalSenseBits.items():
            if v & signal_sense:
                print(f' {k}', end='')
    print('')


def set_SignalSense(axis_id: int, value: str) -> int:
    if value == '--help':
        return show_SignalSenseValues()
    signal_sense = pmd.GetSignalSense(PMDAxis(axis_id)).value
    if value[0] == '+' or value[0] == '-':
        if value[1:] not in allSignalSenseBits.keys():
            return bad_param('bad property value', show_SignalSenseValues)
        if value[0] == '+':
            signal_sense |= allSignalSenseBits[value[1:]].value
        else:
            signal_sense &= ~allSignalSenseBits[value[1:]].value
    else:
        signal_sense = check_SignalSense(value)
        if signal_sense is None:
            return bad_param('bad property value', show_SignalSenseValues)
    pmd.SetSignalSense(PMDAxis(axis_id), PMDSignalSense(signal_sense))
    print_SignalSense(axis_id)
    return os.EX_OK


##################################################################
# actual position

def show_ActualPositionValues() -> int:
    print('Valid values for ActualPosition are:')
    print('    -2147483647 - 2147483647')
    return os.EX_OK


def check_ActualPosition(value: str) -> Optional[int]:
    try:
        actual_position = int(value)
    except ValueError:
        return None
    if actual_position < -2147483647 or actual_position > 2147483647:
        return None
    return actual_position


def get_ActualPosition(axis_id: int) -> int:
    return pmd.GetActualPosition(PMDAxis(axis_id))


def print_ActualPosition(axis_id: int) -> None:
    print(f'  ActualPosition {get_ActualPosition(axis_id)}')


def set_ActualPosition(axis_id: int, value:str) -> int:
    if value == '--help':
        return show_ActualPositionValues()
    actual_position = check_ActualPosition(value)
    if actual_position is None:
        return bad_param('bad property value', show_ActualPositionValues)
    pmd.SetActualPosition(PMDAxis(axis_id), actual_position)
    print_ActualPosition(axis_id)
    return os.EX_OK


##################################################################
# profile mode

allProfileModes = {
    'Trapezoidal':        PMDProfileMode.TRAPEZOIDAL,
    'VelocityContouring': PMDProfileMode.VELOCITY_CONTOURING,
    'S-curve':            PMDProfileMode.S_CURVE,
    'ElectronicGear':     PMDProfileMode.ELECTRONIC_GEAR
}


def show_ProfileModes() -> int:
    return show_values_of(allProfileModes, 'ProfileMode')


def check_ProfileMode(value: str) -> Optional[str]:
    return value if value in allProfileModes.keys() else None


def get_ProfileMode(axis_id: int) -> str:
    profile_mode = pmd.GetProfileMode(PMDAxis(axis_id))
    for k, v in allProfileModes.items():
        if v == profile_mode:
            return k
    return 'unknown'


def print_ProfileMode(axis_id: int) -> None:
    print(f'  ProfileMode {get_ProfileMode(axis_id)}')


def set_ProfileMode(axis_id: int, value: str) -> int:
    if value == '--help':
        return show_ProfileModes()
    profile_mode = check_ProfileMode(value)
    if profile_mode is None:
        return bad_param('bad property value', show_ProfileModes)
    pmd.SetProfileMode(PMDAxis(axis_id), allProfileModes[profile_mode])
    print_ProfileMode(axis_id)
    return os.EX_OK


##################################################################
# velocity

max_velocity = 0.0


def show_VelocityValues() -> int:
    print(f'Valid values for Velocity are:')
    print(f'    0 - {max_velocity:5.3f} (steps per second)\n')
    return os.EX_OK


def check_Velocity(value: str) -> Optional[float]:
    try:
        velocity = float(value)
    except ValueError:
        return None
    if velocity < 0.0 or velocity > max_velocity:
        return None
    return velocity


def get_Velocity(axis_id: int) -> float:
    steps_per_65536_cycles = pmd.GetVelocity(PMDAxis(axis_id))
    usecs_per_cycle = pmd.GetSampleTime()
    microsteps_per_step = get_microstep_setting(pmd, axis_id)
    return (steps_per_65536_cycles * (USECS_PER_SEC / 65536)) / (usecs_per_cycle * microsteps_per_step)


def print_Velocity(axis_id: int) -> None:
    print(f'  Velocity {get_Velocity(axis_id):5.3f}')


def set_Velocity(axis_id: int, value: str) -> int:
    global max_velocity
    usecs_per_cycle = pmd.GetSampleTime()
    microsteps_per_step = get_microstep_setting(pmd, axis_id)
    max_velocity = (2147483647 * (USECS_PER_SEC / 65536)) / (usecs_per_cycle * microsteps_per_step)
    if value == '--help':
        return show_VelocityValues()
    steps_per_second = check_Velocity(value)
    if steps_per_second is None:
        return bad_param('bad property value', show_VelocityValues)
    steps_per_65536_cycles = round(steps_per_second * (65536 / USECS_PER_SEC) * usecs_per_cycle * microsteps_per_step)
    pmd.SetVelocity(PMDAxis(axis_id), steps_per_65536_cycles)
    print_Velocity(axis_id)
    return os.EX_OK


##################################################################
# acceleration

max_acceleration = 0.0


def show_AccelerationValues() -> int:
    print(f'Valid values for Acceleration are:')
    print(f'    0 - {max_acceleration:5.3f} (steps per second^2)\n')
    return os.EX_OK


def check_Acceleration(value: str) -> Optional[float]:
    try:
        acceleration = float(value)
    except ValueError:
        return None
    if acceleration < 0.0 or acceleration > max_acceleration:
        return None
    return acceleration


def get_Acceleration(axis_id: int) -> float:
    steps_per_65536_cycles_squared = pmd.GetAcceleration(PMDAxis(axis_id))
    usecs_per_cycle = pmd.GetSampleTime()
    microsteps_per_step = get_microstep_setting(pmd, axis_id)
    return (steps_per_65536_cycles_squared * (USECS_PER_SEC / 65536)) / (usecs_per_cycle * microsteps_per_step)


def print_Acceleration(axis_id: int) -> None:
    print(f'  Acceleration {get_Acceleration(axis_id):5.3f}')


def set_Acceleration(axis_id: int, value: str) -> int:
    global max_acceleration
    usecs_per_cycle = pmd.GetSampleTime()
    microsteps_per_step = get_microstep_setting(pmd, axis_id)
    max_acceleration = (2147483647 * (USECS_PER_SEC / 65536)) / (usecs_per_cycle * microsteps_per_step)
    if value == '--help':
        return show_AccelerationValues()
    steps_per_second_squared = check_Acceleration(value)
    if steps_per_second_squared is None:
        return bad_param('bad property value', show_AccelerationValues)
    steps_per_65536_cycles_squared = \
        round(steps_per_second_squared * (65536 / USECS_PER_SEC) * usecs_per_cycle * microsteps_per_step)
    pmd.SetAcceleration(PMDAxis(axis_id), steps_per_65536_cycles_squared)
    print_Acceleration(axis_id)
    return os.EX_OK


##################################################################
# jerk

max_jerk = 0.0


def show_JerkValues() -> int:
    print(f'Valid values for Jerk are:')
    print(f'    0 - {max_jerk:4.6} (steps per second^3)\n')
    return os.EX_OK


def check_Jerk(value: str) -> Optional[float]:
    try:
        jerk = float(value)
    except ValueError:
        return None
    if jerk < 0.0 or jerk > max_jerk:
        return None
    return jerk


def get_Jerk(axis_id: int) -> float:
    steps_per_2_to_the_32_cycles_cubed = pmd.GetJerk(PMDAxis(axis_id))
    usecs_per_cycle = pmd.GetSampleTime()
    microsteps_per_step = get_microstep_setting(pmd, axis_id)
    return (steps_per_2_to_the_32_cycles_cubed * (USECS_PER_SEC / pow(2, 32))) / (usecs_per_cycle * microsteps_per_step)


def print_Jerk(axis_id: int) -> None:
    print(f'  Jerk {get_Jerk(axis_id):4.6f}')


def set_Jerk(axis_id: int, value: str) -> int:
    global max_jerk
    usecs_per_cycle = pmd.GetSampleTime()
    microsteps_per_step = get_microstep_setting(pmd, axis_id)
    max_jerk = (2147483647 * (USECS_PER_SEC / pow(2, 32))) / (usecs_per_cycle * microsteps_per_step)
    if value == '--help':
        return show_JerkValues()
    steps_per_second_cubed = check_Jerk(value)
    if steps_per_second_cubed is None:
        return bad_param('bad property value', show_JerkValues)
    steps_per_2_to_the_32_cycles_cubed = \
        round(steps_per_second_cubed * (pow(2, 32) / USECS_PER_SEC) * usecs_per_cycle * microsteps_per_step)
    pmd.SetJerk(PMDAxis(axis_id), steps_per_2_to_the_32_cycles_cubed)
    print_Jerk(axis_id)
    return os.EX_OK


##################################################################
# limits enabled

allLimitsEnabledValues = {
    'FALSE': False,
    'TRUE':  True
}


def show_LimitsEnabledValues() -> int:
    return show_values_of(allLimitsEnabledValues, 'LimitsEnabled')


def check_LimitsEnabledValue(value: str) -> Optional[str]:
    return value if value in allLimitsEnabledValues.keys() else None


def get_LimitsEnabled(axis_id: int) -> str:
    enabled = True
    action = pmd.GetEventAction(PMDAxis(axis_id), PMDEvent.POSITIVE_LIMIT)
    if action != PMDAction.ABRUPT_STOP_POSITION_ERROR_CLEAR:
        enabled = False
    else:
        action = pmd.GetEventAction(PMDAxis(axis_id), PMDEvent.NEGATIVE_LIMIT)
        if action != PMDAction.ABRUPT_STOP_POSITION_ERROR_CLEAR:
            enabled = False
    for k, v in allLimitsEnabledValues.items():
        if enabled == v:
            return k
    return 'unknown'


def print_LimitsEnabled(axis_id: int) -> None:
    print(f'  LimitsEnabled {get_LimitsEnabled(axis_id)}')


def set_LimitsEnabled(axis_id: int, value: str) -> int:
    if value == '--help':
        return show_LimitsEnabledValues()
    limits_enabled = check_LimitsEnabledValue(value)
    if limits_enabled is None:
        return bad_param('bad property value', show_LimitsEnabledValues)
    if limits_enabled == 'TRUE':
        action = PMDAction.ABRUPT_STOP_POSITION_ERROR_CLEAR
    else:
        action = PMDAction.NONE
    pmd.SetEventAction(PMDAxis(axis_id), PMDEvent.POSITIVE_LIMIT, action)
    pmd.SetEventAction(PMDAxis(axis_id), PMDEvent.NEGATIVE_LIMIT, action)
    print_LimitsEnabled(axis_id)
    return os.EX_OK


##################################################################
# max position error


def show_MaxPositionErrorValues() -> int:
    print('Valid values for MaxPositionError are:')
    print('    0 - 2147483647')
    return os.EX_OK


def check_MaxPositionError(value: str) -> Optional[int]:
    try:
        max_position_error = int(value)
    except ValueError:
        return None
    if max_position_error < 0 or max_position_error > 2147483647:
        return None
    return max_position_error


def get_MaxPositionError(axis_id: int) -> int:
    return pmd.GetPositionErrorLimit(PMDAxis(axis_id))


def print_MaxPositionError(axis_id: int) -> None:
    print(f'  MaxPositionError {get_MaxPositionError(axis_id)}')


def set_MaxPositionError(axis_id: int, value:str) -> int:
    if value == '--help':
        return show_MaxPositionErrorValues()
    max_position_error = check_MaxPositionError(value)
    if max_position_error is None:
        return bad_param('bad property value', show_MaxPositionErrorValues)
    pmd.SetPositionErrorLimit(PMDAxis(axis_id), max_position_error)
    print_MaxPositionError(axis_id)
    return os.EX_OK


##################################################################
# properties


def show_properties() -> int:
    print('Valid properties are:')
    for i in allProperties:
        print(f'    {i}')
    return os.EX_OK


def print_property(axis_id: int, property: str) -> int:
    if property == 'RunCurrent':
        print_RunCurrent(axis_id)
    elif property == 'HoldCurrent':
        print_HoldCurrent(axis_id)
    elif property == 'Microstepping':
        print_Microstepping(axis_id)
    elif property == 'EncoderSource':
        print_EncoderSource(axis_id)
    elif property == 'CountsPerRev':
        print_CountsPerRev(axis_id)
    elif property == 'StepsPerRev':
        print_StepsPerRev(axis_id)
    elif property == 'PositionUnits':
        print_PositionUnits(axis_id)
    elif property == 'SignalSense':
        print_SignalSense(axis_id)
    elif property == 'ActualPosition':
        print_ActualPosition(axis_id)
    elif property == 'ProfileMode':
        print_ProfileMode(axis_id)
    elif property == 'Velocity':
        print_Velocity(axis_id)
    elif property == 'Acceleration':
        print_Acceleration(axis_id)
    elif property == 'Jerk':
        print_Jerk(axis_id)
    elif property == 'LimitsEnabled':
        print_LimitsEnabled(axis_id)
    elif property == 'MaxPositionError':
        print_MaxPositionError(axis_id)
    return os.EX_OK


def show_all_property_values(axis_id: int) -> int:
    for i in allProperties:
        print_property(axis_id, i)
    return os.EX_OK


def show_property_value(axis_id: int, property: str) -> int:
    if property not in allProperties:
        return bad_param('unrecognized property name', show_properties)
    return print_property(axis_id, property)


def set_property_value(axis_id: int, property: str, value: str) -> int:
    if property not in allProperties:
        return bad_param('unrecognized property name', show_properties)
    if property == 'RunCurrent':
        return set_RunCurrent(axis_id, value)
    elif property == 'HoldCurrent':
        return set_HoldCurrent(axis_id, value)
    elif property == 'Microstepping':
        return set_Microstepping(axis_id, value)
    elif property == 'EncoderSource':
        return set_EncoderSource(axis_id, value)
    elif property == 'CountsPerRev':
        return set_CountsPerRev(axis_id, value)
    elif property == 'StepsPerRev':
        return set_StepsPerRev(axis_id, value)
    elif property == 'PositionUnits':
        return set_PositionUnits(axis_id, value)
    elif property == 'SignalSense':
        return set_SignalSense(axis_id, value)
    elif property == 'ActualPosition':
        return set_ActualPosition(axis_id, value)
    elif property == 'ProfileMode':
        return set_ProfileMode(axis_id, value)
    elif property == 'Velocity':
        return set_Velocity(axis_id, value)
    elif property == 'Acceleration':
        return set_Acceleration(axis_id, value)
    elif property == 'Jerk':
        return set_Jerk(axis_id, value)
    elif property == 'LimitsEnabled':
        return set_LimitsEnabled(axis_id, value)
    elif property == 'MaxPositionError':
        return set_MaxPositionError(axis_id, value)
    return software_bug()


def load_configuration(file_name: str) -> int:
    with open(file_name, 'r') as config_file:
        config = json.load(config_file)
    axes = config['axes']
    for axis_id in range(0, 4):
        print(f'Axis {axis_id}:')
        settings = axes[axis_id]['axis']['settings']
        set_RunCurrent(axis_id, str(settings['RunCurrent']))
        set_HoldCurrent(axis_id, str(settings['HoldCurrent']))
        set_Microstepping(axis_id, str(settings['Microstepping']))
        if settings['EncoderSource'] != 'Loopback':
            set_EncoderSource(axis_id, settings['EncoderSource'])
        set_CountsPerRev(axis_id, str(settings['CountsPerRev']))
        set_StepsPerRev(axis_id, str(settings['StepsPerRev']))
        set_PositionUnits(axis_id, settings['PositionUnits'])
        set_SignalSense(axis_id, settings['SignalSense'])
        set_ProfileMode(axis_id, settings['ProfileMode'])
        set_Velocity(axis_id, str(settings['Velocity']))
        set_Acceleration(axis_id, str(settings['Acceleration']))
        set_Jerk(axis_id, str(settings['Jerk']))
        set_LimitsEnabled(axis_id, settings['LimitsEnabled'])
        set_MaxPositionError(axis_id, str(settings['MaxPositionError']))
    return os.EX_OK


def save_configuration(file_name: str) -> int:
    axes = []
    for axis_id in range(0, 4):
        axis = {'id': axis_id}
        settings = {}
        settings['RunCurrent'] = get_RunCurrent(axis_id)
        settings['HoldCurrent'] = get_HoldCurrent(axis_id)
        settings['Microstepping'] = get_Microstepping(axis_id)
        settings['EncoderSource'] = get_EncoderSource(axis_id)
        settings['CountsPerRev'] = get_CountsPerRev(axis_id)
        settings['StepsPerRev'] = get_StepsPerRev(axis_id)
        settings['PositionUnits'] = get_PositionUnits(axis_id)
        settings['SignalSense'] = get_SignalSense(axis_id)
        settings['ProfileMode'] = get_ProfileMode(axis_id)
        settings['Velocity'] = get_Velocity(axis_id)
        settings['Acceleration'] = get_Acceleration(axis_id)
        settings['Jerk'] = get_Jerk(axis_id)
        settings['LimitsEnabled'] = get_LimitsEnabled(axis_id)
        settings['MaxPositionError'] = get_MaxPositionError(axis_id)
        axis['settings'] = settings
        axes.append({'axis': axis})
    config = {'axes': axes}
    with open(file_name, 'w') as config_file:
        json.dump(config, config_file, indent=2)
    return os.EX_OK


argc = len(sys.argv)

if argc == 1 or (argc == 2 and sys.argv[1] == '--help'):
    sys.exit(show_usage())

if argc > 4:
    sys.exit(bad_param('unrecognized command parameters', show_usage))

if argc == 3:
    if sys.argv[1] == 'load':
        sys.exit(load_configuration(sys.argv[2]))
    elif sys.argv[1] == 'save':
        sys.exit(save_configuration(sys.argv[2]))

try:
    axis_id = int(sys.argv[1])
except ValueError:
    sys.exit(bad_param('bad axis number', show_usage))
if axis_id < 0 or axis_id > 3:
    sys.exit(bad_param('axis number out of range (0-3)', show_usage))

if argc == 2:
    sys.exit(show_all_property_values(axis_id))
if argc == 3:
    sys.exit(show_property_value(axis_id, sys.argv[2]))
sys.exit(set_property_value(axis_id, sys.argv[2], sys.argv[3]))
