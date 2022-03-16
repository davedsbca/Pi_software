import time

from PY_Motion.main import PMDAxisInterface
from PY_Motion.pmd_types import *


def print_axis_state_header() -> None:
    print('   Time (s)    Axis Flags     Target    Encoder  Pos Error  Event  Activ Signal  Error')


def print_axis_state(pmd: PMDAxisInterface, axis_id: int) -> PMDActivityStatus:
    tv = time.time()
    axis = PMDAxis(axis_id)
    event_status = pmd.GetEventStatus(axis).value
    activity_status = pmd.GetActivityStatus(axis)
    signal_status = pmd.GetSignalStatus(axis)
    instruction_error = pmd.GetInstructionError()
    target_position = pmd.GetPosition(axis)
    actual_position = pmd.GetActualPosition(axis)
    position_error = pmd.GetPositionError(axis)
    flags = list('    ')
    if not (signal_status & PMDSignalStatus.NEGATIVE_LIMIT):
        flags[0] = '-'
    if not (signal_status & PMDSignalStatus.POSITIVE_LIMIT):
        flags[1] = '+'
    if not (signal_status & PMDSignalStatus.ENCODER_INDEX):
        flags[2] = 'I'
    if not (signal_status & PMDSignalStatus.HOME):
        flags[3] = 'H'
    flags = ''.join(flags)
    signal_status = signal_status.value
    print(
        f'{tv:14.3f} {axis_id:4} {flags:5} {target_position:10} {actual_position:10} {position_error:10}',
        f'0x{event_status:04x} 0x{activity_status.value:04x} 0x{signal_status:04x} 0x{instruction_error:04x}'
    )
    return activity_status
