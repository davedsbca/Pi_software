from signal import sigpending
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
MOTOR_STATUS_IO_BASE_ADDR = 0x05
MOTOR_RESPONSE_IO_BASE_ADDR = 0x06


pmd = PMDAxisInterface()
pmd.SetupAxisInterface_Serial('/dev/ttyAMA1', 115200)

mres_to_microstep_map = {
    0b1000: 1,
    0b0111: 2,
    0b0110: 4,
    0b0101: 8,
    0b0100: 16,
    0b0011: 32,
    0b0010: 64,
    0b0001: 128,
    0b0000: 256
}

control = pmd.ReadIO(MOTOR_CONTROL_IO_BASE_ADDR + motor * 8)
print(f'DRVCTRL = {control:#06x}')
print('  Bit       09 INTPOL = ', end='')
if control & 0x0020:
    print('1 = Step pulse interpolation x16')
else:
    print('0 = Step pulse interpolation disabled')
print('  Bit       08 DEDGE  = ', end='')
if control & 0x0010:
    print('1 = Double edge (rising & falling) step pulses')
else:
    print('0 = Single edge (rising) step pulses')
mres = control & 0x0f
print(f'  Bits 03 - 00 MRES = {mres:#03x} = {mres_to_microstep_map[mres]} microsteps per step')

tbl_to_blanking_interval_map = {
    0b00: 16,
    0b01: 24,
    0b10: 36,
    0b11: 54
}

hdec_to_hysteresis_decr_map = {
    0b00: 16,
    0b01: 32,
    0b10: 48,
    0b11: 64
}

config = pmd.ReadIO(MOTOR_CONFIG_IO_BASE_ADDR + motor * 8)
pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR + motor * 8, config & 0xFFCF)
config = pmd.ReadIO(MOTOR_CONFIG_IO_BASE_ADDR + motor * 8)
chm = config & 0x0800
chopper = pmd.ReadIO(MOTOR_CHOPPER_IO_BASE_ADDR + motor * 8)
print(f'CHOPCONF = {chopper:#06x}')
tbl = chopper >> 14
print(f'  Bits 15 - 14 TBL = {tbl:#03x} = Blanking time {tbl_to_blanking_interval_map[tbl]} clock periods')
print('  Bit       13 RNDTF = ', end='')
if chopper & 0x2000:
    print('1 = Random TOFF time')
else:
    print('0 = Fixed TOFF time')
if chm:
    print('  Bit       12 HDEC1 = ', end='')
    if (chopper & 0x1000):
        print('1 = Only timer terminates fast decay phase')
    else:
        print('0 = Current comparator can terminate fast decay phase')
else:
    hdec = (chopper & 0x1800) >> 11
    print(f'  Bits 12 - 11 HDEC = {hdec:#03x} = Hysteresis decrement {hdec_to_hysteresis_decr_map[hdec]} clock periods')
hend = (chopper & 0x0780) >> 7
print(f'  Bits 10 - 07 HEND = {hend:#03x} = ', end='')
if chm:
    print(f'Sine wave offset {hend - 3}')
else:
    print(f'Hysteresis end {hend - 3}')
hstrt = (chopper & 0x0070) >> 4
if chm:
    print('  Bit 11, Bits 06 - 04 HSTRT = ', end='')
    if (chopper & 0x0800):
        hstrt += 8
    print(f'{hstrt:#06x} = Fast decay time {hstrt} clock periods')
else:
    print(f'  Bits 06 - 04 HSTRT = {hstrt:#03x} = Hysteresis start offset {hstrt + 1}')
toff = chopper & 0x000F
print(f'  Bits 03 - 00 TOFF = {toff:#03x} = ', end='')
if toff == 0:
    print('MOSFET disable')
else:
    print(f'Slow decay time {24 + 32 * toff} clock periods')

sedn_to_samples_map = {
    0b00: 32,
    0b01: 8,
    0b10: 2,
    0b11: 1
}

seup_to_increment_map = {
    0b00: 1,
    0b01: 2,
    0b10: 4,
    0b11: 8
}

coolstep = pmd.ReadIO(MOTOR_COOLSTEP_IO_BASE_ADDR + motor * 8)
print(f'SMARTEN = {coolstep:#06x} (CoolStep)')
print('  Bit       15 SEIMIN = ', end='')
if coolstep & 0x8000:
    print('1 = Minimum CoolStep current 1/4 CS')
else:
    print('0 = Minumum CoolStep current 1/2 CS')
sedn = (coolstep & 0x6000) >> 13
print(f'  Bits 14 - 13 SEDN = {sedn:#03x} = Current decrement speed {sedn_to_samples_map[sedn]} samples')
semax = (coolstep & 0x0f00) >> 8
print(f'  Bits 11 - 08 SEMAX = {semax:#03x} = Upper CoolStep threshold offset {semax}')
seup = (coolstep & 0x0060) >> 5
print(f'  Bits 06 - 05 SEUP = {seup:#03x} = Current increment size {seup_to_increment_map[seup]}')
semin = coolstep & 0x000f
print(f'  Bits 03 - 00 SEMIN = {semin:#03x} = ', end='')
if semin == 0:
    print('CoolStep disabled')
else:
    print(f'Lower CoolStep threshold {semin}')

stallgrd = pmd.ReadIO(MOTOR_STALLGRD_IO_BASE_ADDR + motor * 8)
print(f'SGCSCONF = {stallgrd:#06x} (StallGuard)')
print('  Bit       15 SFILT = ', end='')
if (stallgrd & 0x8000):
    print('1 = Filtered mode')
else:
    print('0 = Standard Mode')
sgt = (stallgrd & 0x7f00) >> 8
sgt_value = sgt if sgt < 64 else -64 + sgt
print(f'  Bits 14 - 08 SGT = {sgt:#04x} = Stallguard threshold value {sgt_value}')
cs = stallgrd & 0x001f
print(f'  Bits 04 - 00 CS = {cs:#04x} = Current scale {cs + 1}/32')

slp_to_slope_ctrl_map = {
    0b00: 'Minimum',
    0b01: 'Minimum (+tc)',
    0b10: 'Medium (+tc)',
    0b11: 'Maximum'
}

ts2g_to_time_map = {
    0b00: 3.2,
    0b01: 1.6,
    0b10: 1.2,
    0b11: 0.8
}

rdsel_to_value_map = {
    0b00: 'Microstep position',
    0b01: 'Stallguard level',
    0b10: 'Stallguard & CoolStep current levels',
    0b11: 'Status flags & detectors'
}

print(f'DRVCONF = {config:#06x}')
slph = (config & 0xC000) >> 14
print(f'  Bits 15 - 14 SLPH = {slph:#03x} = Slope control, high side: {slp_to_slope_ctrl_map[slph]}')
slpl = (config & 0x3000) >> 12
print(f'  Bits 13 - 12 SLPL = {slpl:#03x} = Slope control, low side: {slp_to_slope_ctrl_map[slpl]}')
print('  Bit       11 CHM = ', end='')
if chm:
    print('1 = Constant TOFF with fast decay time chopper mode')
else:
    print('0 = Standard chopper mode (SpreadCycle)')
print('  Bit       10 DISS2G = ', end='')
if config & 0x0400:
    print('1 = Short to GND protection disabled')
else:
    print('0 = Short to GND protection enabled')
ts2g = (config & 0x0300) >> 8
print(f'  Bits 09 - 08 TS2G = {ts2g:#03x} = Short to GND detection {ts2g_to_time_map[ts2g]}\u03BCs')
print('  Bit       07 ENN = ', end='')
if config & 0x0080:
    print('1 = MOSFET disabled')
else:
    print('0 = MOSFET enabled')
print('  Bit       06 VSENSE = ', end='')
if config & 0x0040:
    print('1 = Full scale sense resistor voltage 165mV')
else:
    print('0 = Full scale sense resistor voltage 310mV')
rdsel = (config & 0x0030) >> 4
print(f'  Bits 05 - 04 RDSEL = {rdsel:#03x} = Readout select {rdsel_to_value_map[rdsel]}')
print('  Bit       03 OTSENS = ', end='')
if config & 0x0008:
    print('1 = Sensitive shutdown at 136\N{DEGREE SIGN}C')
else:
    print('0 = Shutdown at 150\N{DEGREE SIGN}C')
print('  Bit       02 SHRTSENS = ', end='')
if config & 0x0004:
    print('1 = Short to GND high sensitivity')
else:
    print('0 = Short to GND low sensitivity')
print('  Bit       01 EN_PFD = ', end='')
if config & 0x0002:
    print('1 = Motor dampening enabled')
else:
    print('0 = No addional motor dampening')
print('  Bit       00 EN_S2VS = ', end='')
if config & 0x0001:
    print('1 = Short to VS and clock failsafe protection enabled')
else:
    print('0 = Short to VS and clock failsafe protection disabled')

status = pmd.ReadIO(MOTOR_STATUS_IO_BASE_ADDR + motor * 8)
print(f'STATUS = {status:#06x}')
if status & 0x8000:
    print('  DRVCONF updating!')
if status & 0x4000:
    print('  SGCSCONF updating!')
if status & 0x2000:
    print('  SMARTEN updating!')
if status & 0x1000:
    print('  CHOPCONF updating!')
if status & 0x0800:
    print('  DRVCTRL updating!')
print('  Bit       07 STST = ', end='')
if status & 0x0080:
    print('1 = Standstill detected')
else:
    print('0 = No standstill detected')
print('  Bit       06 OLB = ', end='')
if status & 0x0040:
    print('1 = Open load detected')
else:
    print('0 = No open load detected')
print('  Bit       05 OLA = ', end='')
if status & 0x0020:
    print('1 = Open load detected')
else:
    print('0 = No open load detected')
print('  Bit       04 SHORTB = ', end='')
if status & 0x0010:
    print('1 = Short detected')
else:
    print('0 = No short detected')
print('  Bit       03 SHORTA = ', end='')
if status & 0x0008:
    print('1 = Short detected')
else:
    print('0 = No short detected')
print('  Bit       02 OTPW = ', end='')
if status & 0x0004:
    print('1 = Overtemperature warning active')
else:
    print('0 = No overtemperature waning')
print('  Bit       01 OT = ', end='')
if status & 0x0002:
    print('1 = Overtemperature shutdown has occurred')
else:
    print('0 = No overtemperature shutdown')
print('  Bit       00 SG = ', end='')
if status & 0x0001:
    print('1 = Motor stall detected')
else:
    print('0  = No motor stall detected')

print('RESPONSE = ')
print('  RDSEL = 0x0')
config = (config & 0xFFCF) | 0x0010
pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR + motor * 8, config)
mstep = pmd.ReadIO(MOTOR_RESPONSE_IO_BASE_ADDR + motor * 8)
print(f'    Bits 09 - 00 MSTEP = {mstep:#06x} = Microstep sine table position {mstep}')
print('  RDSEL = 0x1')
config = (config & 0xFFCF) | 0x0020
pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR + motor * 8, config)
sg = pmd.ReadIO(MOTOR_RESPONSE_IO_BASE_ADDR + motor * 8)
print(f'    Bits 09 - 00 SG = {sg:#06x} = Stallguard value {sg}')
print('  RDSEL = 0x2')
config = (config & 0xFFCF) | 0x0030
pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR + motor * 8, config)
sghi = pmd.ReadIO(MOTOR_RESPONSE_IO_BASE_ADDR + motor * 8)
se = sghi & 0x001F
sghi = sghi & 0xFFE0
print(f'    Bits 09 - 05 SGHI = {sghi:#06x} = Stallguard value {sghi} (top 5 bits only)')
print(f'    Bits 04 - 00 SE = {se:#04x} = CoolStep scaling value {se}')
print('  RDSEL = 0x3')
config = config & 0xFFCF
pmd.WriteIO(MOTOR_CONFIG_IO_BASE_ADDR + motor * 8, config)
diag = pmd.ReadIO(MOTOR_RESPONSE_IO_BASE_ADDR + motor * 8)
print('    Bit       09 UV_7V = ', end='')
if diag & 0x0200:
    print('1 = Undervoltage detected')
else:
    print('0 = No undervoltage detected')
print('    Bit       08 ENN = ', end='')
if diag & 0x0100:
    print('1 = Power MOSFET disabled')
else:
    print('0 = Power MOSFET enabled')
print('    Bit       07 S2VSB = ', end='')
if diag & 0x0080:
    print('1 = VSB low-side short detected')
else:
    print('0 = VSB no low-side short detected')
print('    Bit       06 S2GB = ', end='')
if diag & 0x0040:
    print('1 = VSB high-side short detected')
else:
    print('0 = VSB no high-side short detected')
print('    Bit       05 S2VSA = ', end='')
if diag & 0x0020:
    print('1 = VSA low-side short detected')
else:
    print('0 = VSA no low-side short detected')
print('    Bit       04 S2GA = ', end='')
if diag & 0x0010:
    print('1 = VSA high-side short detected')
else:
    print('0 = VSA no high-side short detected')
print('    Bit       03 OT150 = ', end='')
if diag & 0x0008:
    print('1 = Overtemperature 150\N{DEGREE SIGN}C threshold exceeded')
else:
    print('0 = Temperature under 150\N{DEGREE SIGN}C threshold')
print('    Bit       02 OT136 = ', end='')
if diag & 0x0004:
    print('1 = Overtemperature 136\N{DEGREE SIGN}C threshold exceeded')
else:
    print('0 = Temperature under 136\N{DEGREE SIGN}C threshold')
print('    Bit       01 OT120 = ', end='')
if diag & 0x0002:
    print('1 = Overtemperature 120\N{DEGREE SIGN}C threshold exceeded')
else:
    print('0 = Temperature under 120\N{DEGREE SIGN}C threshold')
print('    Bit       00 OT100 = ', end='')
if diag & 0x0001:
    print('1 = Overtemperature 100\N{DEGREE SIGN}C threshold exceeded')
else:
    print('0 = Temperature under 100\N{DEGREE SIGN}C threshold')
