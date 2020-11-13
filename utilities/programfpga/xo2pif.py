# xo2pif.py
# Copyright 2019 LCOGT, Inc.
#
# Creative Commons Attribution-ShareAlike 3.0 License (Unported)
# https://creativecommons.org/licenses/by-sa/3.0/us/legalcode
#
# Attibution:
# Portions sourced from Bugblat PIF_2 board firmware/software bundle
# Copyright (c) 2001 to 2013  te
# Copyright (c) Tim 2013
# https://www.bugblat.com/products/pif/index.html
# https://github.com/bugblat/pif2

import spidev
import time

# XO2 Programming Interface
#
# -----------------------------------------------------------------------------
# UFM (Sector 1) Commands
# -----------------------------------------------------------------------------
#
#  Read Status Reg        0x3C  Read the 4-byte Configuration Status Register
#
#  Check Busy Flag        0xF0  Read the Configuration Busy Flag status
#
#  Bypass                 0xFF  Null operation.
#
#  Enable Config I'face   0x74  Enable Transparent UFM access - All user I/Os
#  (Transparent Mode)           (except the hardened user SPI port) are governed
#                               by the user logic, the device remains in User
#                               mode. (The subsequent commands in this table
#                               require the interface to be enabled.)
#
#  Enable Config I'face   0xC6  Enable Offline UFM access - All user I/Os
#  (Offline Mode)               (except persisted sysCONFIG ports) are tri-stated
#                               User logic ceases to function, UFM remains
#                               accessible, and the device enters 'Offline'
#                               access mode. (The subsequent commands in this
#                               table require the interface to be enabled.)
#
#  Disable Config I'face  0x26  Disable the configuration (UFM) access.
#
#  Set Address            0xB4  Set the UFM sector 14-bit Address Register
#
#  Init UFM Address       0x47  Reset to the Address Register to point to the
#                               first UFM page (sector 1, page 0).
#
#  Read UFM               0xCA  Read the UFM data. Operand specifies number
#                               pages to read and number of dummy bytes to
#                               prepend. Address Register is post-incremented.
#
#  Erase UFM              0xCB  Erase the UFM sector only.
#
#  Program UFM            0xC9  Write one page of data to the UFM. Address
#                               Register is post-incremented.
#
# -----------------------------------------------------------------------------
# Config Flash (Sector 0) Commands
# -----------------------------------------------------------------------------
#
#  Read Device ID code    0xE0  Read the 4-byte Device ID (0x01 2b 20 43)
#
#  Read USERCODE          0xC0  Read 32-bit USERCODE
#
#  Read Status Reg        0x3C  Read the 4-byte Configuration Status Register
#
#  Check Busy Flag        0xF0  Read the Configuration Busy Flag status
#
#  Refresh                0x79  Launch boot sequence (same as toggling PROGRAMN)
#
#  Flash Check            0x7D  This reads the on-chip config Flash bitstream
#                               and checks the CRC of the Flash bits, without
#                               actually writing the bits to the configuration
#                               SRAM. (This is done in the background during
#                               normal device operation). Query the Flash Check
#                               Status bits of the Status register for result.
#
#  Bypass                 0xFF  Null operation.
#
#  Enable Config I'face   0x74  Enable Transparent Configuration Flash access -
#  (Transparent Mode)           All user I/Os (except the hardened user SPI port)
#                               are governed by the user logic, the device
#                               remains in User mode. (The subsequent commands
#                               in this table require the interface to be
#                               enabled.)
#
#  Enable Config I'face   0xC6  Enable Offline Configuration Flash access -
#  (Offline Mode)               All user I/Os (except persisted sysCONFIG ports)
#                               are tri-stated. User logic ceases to function,
#                               UFM remains accessible, and the device enters
#                               Offline access mode. (The subsequent commands
#                               in this table require the interface to be
#                               enabled.)
#
#  Disable Config I'face  0x26  Exit access mode.
#
#  Set Address            0xB4  Set the 14-bit Address Register
#
#  Verify Device ID       0xE2  Verify device ID with 32-bit input, set Fail
#                               flag if mismatched.
#
#  Init CFG Address       0x46  Reset to the Address Register to point to the
#                               first Config flash page (sector 0, page 0).
#
#  Read Config Flash      0x73  Read the Config Flash data. Operand specifies
#                               number pages to read and number of dummy bytes
#                               to prepend. Address Register is post-incremented.
#
#  Erase Flash            0x0E  Erase the Config Flash, Done bit, Security bits
#                               and USERCODE
#
#  Program Config Flash   0x70  Write 1 page of data to the Config Flash.
#                               Address Register is post-incremented.
#
#  Program DONE           0x5E  Program the Done bit
#
#  Program SECURITY       0xCE  Program the Security bit (Secures CFG Flash
#                               sector)
#
#  Program SECURITY PLUS  0xCF  Program the Security Plus bit
#                               (Secures UFM Sector)
#                               (only valid when Security bit is also set)
#
#  Program USERCODE       0xC2  Program 32-bit USERCODE
#
# -----------------------------------------------------------------------------
# Non-Volatile Register (NVR) Commands
# -----------------------------------------------------------------------------
#
#  Read Trace ID code     0x19  Read 64-bit TraceID.
# -----------------------------------------------------------------------------

FEATURE_ERASE = (1 << 1)
CFG_ERASE     = (1 << 2)
UFM_ERASE     = (1 << 3)

DEFAULT_BUSY_LOOPS = 5

A_ADDR = (0 << 6)
D_ADDR = (1 << 6)

ISC_ERASE            = 0x0e
ISC_DISABLE          = 0x26
ISC_INIT_CFG_ADDR    = 0x46
ISC_INIT_UFM_ADDR    = 0x47
ISC_PROG_DONE        = 0x5e
ISC_PROG_CFG_INCR    = 0x70
ISC_READ_CFG_INCR    = 0x73
ISC_ENABLE_X         = 0x74
ISC_REFRESH          = 0x79
ISC_ENABLE_PROG      = 0xc6
ISC_PROG_UFM_INCR    = 0xc9
ISC_READ_UFM_INCR    = 0xca
ISC_ERASE_UFM        = 0xcb
LSC_WRITE_ADDRESS    = 0xb4

BYPASS               = 0xff
CHECK_BUSY_FLAG      = 0xf0

READ_DEVICE_ID_CODE  = 0xe0
READ_STATUS_REG      = 0x3c
READ_TRACE_ID_CODE   = 0x19

READ_USERCODE        = 0xc0
ISC_PROGRAM_USERCODE = 0xc2

class XO2pif(object):
    def __init__(self):
        pass

    def _isFail(self, handle):
        bfr = [READ_STATUS_REG, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0]
        response = handle.xfer(bfr)
        return (response[-2] & 0x20) == 0x20

    def _isBusy(self, handle):
        bfr = [CHECK_BUSY_FLAG, 0x0, 0x0, 0x0, 0x0]
        response = handle.xfer(bfr)
        return (response[-1] & 0x80) == 0x80

    def pifWaitUntilNotBusy(self, handle, maxloops):
        i = 0
        while maxloops == -1 or i < maxloops:
            if self._isBusy(handle) is False:
                return True
            i = i + 1
        return False

    def pifVersion(self):
        return "xo2pif,Oct 08 2019,19:53:00"

    def pifInit(self):
        spi = spidev.SpiDev()
        spi.open(0, 0)
        spi.max_speed_hz = 8333333
        return spi

    def pifGetDeviceIdCode(self, handle, default_id):
        bfr = [READ_DEVICE_ID_CODE, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0]
        response = handle.xfer(bfr)
        return 1, int.from_bytes(response[-4:], byteorder='big')

    def pifGetTraceId(self, handle):
        bfr = [READ_TRACE_ID_CODE, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0]
        response = handle.xfer(bfr)
        return 1, response[-8:]

    def pifEnableCfgInterfaceTransparent(self, handle):
        bfr = [ISC_ENABLE_X, 0x8, 0x0, 0x0]
        handle.xfer(bfr)
        self.pifWaitUntilNotBusy(handle, -1)
        return 1

    def pifGetUsercode(self, handle):
        bfr = [READ_USERCODE, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0]
        response = handle.xfer(bfr)
        return 1, response[-4:]

    def pifDisableCfgInterface(self, handle):
        bfr = [ISC_DISABLE, 0x0, 0x0]
        handle.xfer(bfr)
        bfr = [BYPASS, 0xff, 0xff, 0xff]
        handle.xfer(bfr)
        return 1

    def pifEraseCfg(self, handle):
        bfr = [ISC_ERASE, CFG_ERASE, 0x0, 0x0]
        handle.xfer(bfr)
        self.pifWaitUntilNotBusy(handle, -1)
        if self._isFail(handle) is True:
            raise RuntimeError('failed to erase configuration flash')
        return 1

    def pifInitCfgAddr(self, handle):
        bfr = [ISC_INIT_CFG_ADDR, 0x0, 0x0, 0x0]
        handle.xfer(bfr)
        return 1

    def pifProgCfgPage(self, handle, page):
        bfr = [ISC_PROG_CFG_INCR, 0x0, 0x0, 0x1]
        bfr.extend(page)
        handle.xfer(bfr)
        self.pifWaitUntilNotBusy(handle, -1)
        if self._isFail(handle) is True:
            raise RuntimeError('failed to write configuration flash page')
        return 1

    def pifReadCfgPage(self, handle):
        bfr = [ISC_READ_CFG_INCR, 0x10, 0x0, 0x1]
        bfr.extend([0x0] * 16)
        response = handle.xfer(bfr)
        return 1, response[-16:]

    def pifProgDone(self, handle):
        bfr = [ISC_PROG_DONE, 0x0, 0x0, 0x0]
        handle.xfer(bfr)
        self.pifWaitUntilNotBusy(handle, -1)
        if self._isFail(handle) is True:
            raise RuntimeError('failed setting DONE bit')
        return 1

    def pifRefresh(self, handle):
        bfr = [ISC_REFRESH, 0x0, 0x0]
        handle.xfer(bfr)
        time.sleep(1.0)
        return 1

    def pifClose(self, handle):
        pass

