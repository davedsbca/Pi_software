import sys
import time

from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *
from motor import MOTOR_CYCLE_TIME_USECS, Motor
from focus import (
    FOCUS_STAGE_LENGTH_MM, FOCUS_STAGE_STEPS_PER_MM, FOCUS_ENCODER_RATIO_COUNTS,
    FOCUS_ENCODER_RATIO_STEPS, FOCUS_MOTOR_DRIVE_CURRENT_AMPS, FOCUS_MOTOR_HOLD_CURRENT_AMPS,
    FOCUS_MOTOR_MICROSTEPPING, FOCUS_ACCELERATION_RAW_VALUE, FOCUS_VELOCITY_RAW_VALUE,
    FOCUS_MOTOR_STOP_TIME_SECS, FOCUS_MOTOR_SETTLE_TIME_SECS, MotionError
)

def show_usage():
    print('''usage: focustest <trials>
  where <trials> = 1 - 999''')

if len(sys.argv) != 2:
    show_usage()
    sys.exit()

trials = int(sys.argv[1])
if trials < 1 or trials > 999:
    show_usage()
    sys.exit()

pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)
axis = PMDAxis(0)
pmd.SetOperatingMode(axis, PMDOperatingMode(0x23))
pmd.SetSignalSense(axis, PMDSignalSense(0x0835))
pmd.SetEncoderSource(axis, PMDEncoderSource.INCREMENTAL)
pmd.SetEncoderToStepRatio(axis, FOCUS_ENCODER_RATIO_COUNTS, FOCUS_ENCODER_RATIO_STEPS)
pmd.SetActualPositionUnits(axis, PMDPositionUnits.STEPS)
pmd.SetEventAction(axis, PMDEvent.NEGATIVE_LIMIT, PMDAction.ABRUPT_STOP)
pmd.SetEventAction(axis, PMDEvent.POSITIVE_LIMIT, PMDAction.ABRUPT_STOP)
motor = Motor(pmd, axis, FOCUS_MOTOR_DRIVE_CURRENT_AMPS, FOCUS_MOTOR_HOLD_CURRENT_AMPS, FOCUS_MOTOR_MICROSTEPPING)
motor.enable_encoder()

def report(msg: str) -> None:
    print(f'{msg:<67}', end='\r', flush=True)


def wait_for_motion_complete() -> None:
    status = pmd.GetActivityStatus(axis)
    while status.in_motion:
        time.sleep(0.1)
        status = pmd.GetActivityStatus(axis)
    time.sleep(FOCUS_MOTOR_STOP_TIME_SECS)
    motor.hold_position()
    time.sleep(FOCUS_MOTOR_SETTLE_TIME_SECS)


psum = 0
pmin = FOCUS_STAGE_LENGTH_MM
pmax = -FOCUS_STAGE_LENGTH_MM
nsum = 0
nmin = FOCUS_STAGE_LENGTH_MM
nmax = -FOCUS_STAGE_LENGTH_MM


print(f'Beginning {trials} trials of limit position reporting')
trial = 0
while trials > 0:
    trial += 1

    # move to the negative limit
    at_negative_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.NEGATIVE_LIMIT
    if not at_negative_limit:
        report(f'  trial #{trial}: moving to negative limit...')
        pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE)
        pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
        pmd.SetActualPosition(axis, 0)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(-round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
        wait_for_motion_complete()
    at_negative_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.NEGATIVE_LIMIT
    if not at_negative_limit:
        raise MotionError('failed to detect negative limit')
    report(f'  trial #{trial}: backing off negative limit...')
    bitmask = PMDSignalStatus.NEGATIVE_LIMIT.value
    value = (bitmask << 16) | bitmask
    breakpt = PMDBreakpoint.BREAKPOINT1
    pmd.SetBreakpointValue(axis, breakpt, value)
    pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
    pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 1)
    pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
    pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
    motor.move_to_position(round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
    wait_for_motion_complete()
    status = pmd.GetEventStatus(axis)
    at_negative_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.NEGATIVE_LIMIT
    if not (status & PMDEventStatus.BREAKPOINT1) or at_negative_limit:
        raise MotionError('failed to back off limit')
    report(f'  trial #{trial}: moving to negative limit again...')
    pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 5)
    pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE >> 4)
    motor.move_to_position(-round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
    wait_for_motion_complete()
    at_negative_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.NEGATIVE_LIMIT
    if not at_negative_limit:
        raise MotionError('failed to detect negative limit')
    pmd.SetActualPosition(axis, 0)

    # move towards the positive limit and coast to a stop when the index is detected
    report(f'  trial #{trial}: moving toward positive limit looking for index...')
    bitmask = PMDSignalStatus.ENCODER_INDEX.value
    value = (bitmask << 16)
    breakpt = PMDBreakpoint.BREAKPOINT1
    pmd.SetBreakpointValue(axis, breakpt, value)
    pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
    pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 1)
    pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
    pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
    motor.move_to_position(round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
    wait_for_motion_complete()
    status = pmd.GetEventStatus(axis)
    if not (status & PMDEventStatus.BREAKPOINT1):
        raise MotionError('failed to detect encoder index moving to positive limit')
    # move towards the negative limit at 1/4 speed and coast to a stop when the index is detected
    report(f'  trial #{trial}: moving toward negative limit looking for index...')
    pmd.SetBreakpointValue(axis, breakpt, value)
    pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
    pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 3)
    pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE >> 2)
    pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
    motor.move_to_position(-round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
    wait_for_motion_complete()
    status = pmd.GetEventStatus(axis)
    if not (status & PMDEventStatus.BREAKPOINT1):
        raise MotionError('failed to detect encoder index moving to negative limit')
    # move towards the postive limit again at 1/16 speed and immediately stop when the index is detected
    report(f'  trial #{trial}: moving toward positive limit again looking for index...')
    pmd.SetBreakpointValue(axis, breakpt, value)
    pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.ABRUPT_STOP, PMDTrigger.SIGNAL_STATUS)
    pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 5)
    pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE >> 4)
    pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
    motor.move_to_position(round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
    wait_for_motion_complete()
    status = pmd.GetEventStatus(axis)
    if not (status & PMDEventStatus.BREAKPOINT1):
        raise MotionError('failed to detect encoder index moving back to positive limit')
    # record distance from negative limit and and zero index position
    negative_limit = -motor.get_position() / FOCUS_STAGE_STEPS_PER_MM
    pmd.SetActualPosition(axis, 0)

    # move to the positive limit
    at_positive_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.POSITIVE_LIMIT
    if not at_positive_limit:
        report(f'  trial #{trial}: moving to positive limit...')
        pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE)
        pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
        pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
        motor.move_to_position(round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
        wait_for_motion_complete()
    at_positive_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.POSITIVE_LIMIT
    if not at_positive_limit:
        raise MotionError('failed to detect positive limit')
    report(f'  trial #{trial}: backing off positive limit...')
    bitmask = PMDSignalStatus.POSITIVE_LIMIT.value
    value = (bitmask << 16) | bitmask
    breakpt = PMDBreakpoint.BREAKPOINT1
    pmd.SetBreakpointValue(axis, breakpt, value)
    pmd.SetBreakpoint(axis, breakpt, axis, PMDAction.SMOOTH_STOP, PMDTrigger.SIGNAL_STATUS)
    pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 1)
    pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
    pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
    motor.move_to_position(-round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
    wait_for_motion_complete()
    status = pmd.GetEventStatus(axis)
    at_positive_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.POSITIVE_LIMIT
    if not (status & PMDEventStatus.BREAKPOINT1) or at_positive_limit:
        raise MotionError('failed to back off limit')
    report(f'  trial #{trial}: moving to positive limit again...')
    pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE >> 5)
    pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE >> 4)
    pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
    motor.move_to_position(round(FOCUS_STAGE_LENGTH_MM * FOCUS_STAGE_STEPS_PER_MM))
    wait_for_motion_complete()
    at_positive_limit = not pmd.GetSignalStatus(axis) & PMDSignalStatus.POSITIVE_LIMIT
    if not at_positive_limit:
        raise MotionError('failed to detect positive limit')
    positive_limit = motor.get_position() / FOCUS_STAGE_STEPS_PER_MM
    
    psum += positive_limit
    if positive_limit < pmin:
        pmin = positive_limit
    if positive_limit > pmax:
        pmax = positive_limit
    nsum += negative_limit
    if negative_limit < nmin:
        nmin = negative_limit
    if negative_limit > nmax:
        nmax = negative_limit
    report(f'  trial #{trial}: positive limit: {positive_limit:.3f} negative limit: {negative_limit:.3f}')
    print('')
    trials -= 1

pmd.SetAcceleration(axis, FOCUS_ACCELERATION_RAW_VALUE)
pmd.SetVelocity(axis, FOCUS_VELOCITY_RAW_VALUE)
pmd.ResetEventStatus(axis, PMDEventStatus.NONE)
motor.move_to_position(0)
wait_for_motion_complete()
print(f'{trial} trials of limit position reporting complete.')
print(f'(avg/min/max) positive limit: {psum/trial:.3f}/{pmin:.3f}/{pmax:.3f} negative limit: {nsum/trial:.3f}/{nmin:.3f}/{nmax:.3f}')
