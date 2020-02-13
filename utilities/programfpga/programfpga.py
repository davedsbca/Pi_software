# programfpga.py
# Copyright 2019 LCOGT, Inc.
#
# Creative Commons Attribution-ShareAlike 3.0 License (Unported)
# https://creativecommons.org/licenses/by-sa/3.0/us/legalcode
#
# Attibution:
# Renamed and modified from Bugblat PIF_2 board firmware/software bundle file pifload.py
# Copyright (c) Tim 2013
# https://www.bugblat.com/products/pif/index.html
# https://github.com/bugblat/pif2

import sys, pifglobs, xo2pif
from pifglobs import *

traceFile = None
DEVICE_NAME_TAG = 'NOTE DEVICE NAME:'

##---------------------------------------------------------
def as4hex(v):
  s = ''
  for i in range(0, 4):
    if i==0:
      s += ''
    else:
      s+= '.'
    s += ('%02X' % v[i])
  return s

##---------------------------------------------------------
def showDeviceID(handle):

  dw = 0xdeadbeef
  res, dw = pifglobs.pif.pifGetDeviceIdCode(handle, dw)
  if (res == 0):
    print("\nread ID code failed\n")
    return "failed"

  deviceID = dw
  print(f'XO2 Device ID: {deviceID:#010x}', end='')

  s = UNRECOGNIZED
  ok = (deviceID & 0xffff0fff) == (0x012ba043 & 0xffff0fff)
  model = (deviceID >> 12) & 0xf;

  if model == 0 :
    s = "XO2-256HE"
  elif model == 1 :
    s = "XO2-640HE"
  elif model == 2 :
    s = "XO2-1200HE"
  elif model == 3 :
    s = "XO2-2000HE"
  elif model == 4 :
    s = "XO2-4000HE"
  elif model == 5 :
    s = "XO2-7000HE"
  elif model == 8:
    s = "XO2-256HC"
  elif model == 9:
    s = "XO2-640HC"
  elif model == 10:
    s = "XO2-1200HC"
  elif model == 11:
    s = "XO2-2000HC"
  elif model == 12:
    s = "XO2-4000HC"
  elif model == 13:
    s = "XO2-7000HC"
  else:
    s = UNRECOGNIZED
    ok = False;

  if ok == True:
    print(' - device is an ' + s)
  else:
    print(' - unrecognised ID!')

  return s

##---------------------------------------------------------
def pageCount(model):
  if model.startswith("XO2-1200"):
    return CFG_PAGE_COUNT_1200
  elif model.startswith("XO2-2000"):
    return CFG_PAGE_COUNT_2000
  elif model.startswith("XO2-4000"):
    return CFG_PAGE_COUNT_4000
  elif model.startswith("XO2-7000"):
    return CFG_PAGE_COUNT_7000
  else:
    return 0

##---------------------------------------------------------
## one byte programmable, seven bytes are die ID
def showTraceID(handle):
  res, tid = pifglobs.pif.pifGetTraceId(handle)

  s = "XO2 Trace ID : "
  for i in range(0, 8):
    if i==0:
      s += ''
    elif i==4:
      s += '_'
    else:
      s+= '.'
    s += ('%02X' % tid[i])
  print(s)
  return (res >= 0)

##---------------------------------------------------------
## EN on  - read from CFG Flash
## EN off - read from SRAM
def showUsercode(handle):
  res = pifglobs.pif.pifEnableCfgInterfaceTransparent(handle)
  res, buff = pifglobs.pif.pifGetUsercode(handle)
  res = pifglobs.pif.pifDisableCfgInterface(handle)
  print(f'XO2 usercode from Flash: {as4hex(buff)}')

  res, buff = pifglobs.pif.pifGetUsercode(handle)
  print(f'XO2 usercode from SRAM: {as4hex(buff)}')

##---------------------------------------------------------
def processLine(line):
  global traceFile
  l = line.strip('\n')
  n = len(l)
  v = []
  for i in range(0, CFG_PAGE_SIZE):
    s = line[(i*8):(i*8+8)]
    x = int(s, 2)
    v.append(x)
    if traceFile:
      traceFile.write('0x%02x,' % x)
      if (i % 4) == 3:
        traceFile.write(' ')
  if traceFile:
    traceFile.write('\n')
  return v

##---------------------------------------------------------
def readJedecFile(fname, dev):
  global traceFile
  print('JEDEC file is ' + fname)

  data = []
  correctDevice = False
  jedecID = None
  f = open(fname, 'r')
  print('starting to read JEDEC file ')
  lnum = 0;
  state = 'initial'

  for line in f:
    lnum += 1
    if (lnum % 250) == 0:
      print('.', end='', flush=True)

    if len(line) < 1:
      continue

    # check JEDEC for, e.g., NOTE DEVICE NAME:  LCMXO2-7000HC-4TQFP144*
    if DEVICE_NAME_TAG in line:
      jedecID = line.strip()
      correctDevice = (dev in line)
      if not correctDevice:
        break

    c0 = line[0]
    valid = (c0=='0') or (c0=='1')
    if state == 'initial':
      if valid:
        print(f'\nfirst configuration data line: {lnum}')
        state = 'inData'
        v = processLine(line)
        data.append(v)
    elif state == 'inData':
      if valid:
        v = processLine(line)
        data.append(v)
      elif c0 == '*':
        state = 'endData'
      else:
        print(f'\nlast configuration data line: {lnum - 1}')
        state = 'finished'
        break
    elif state == 'endData':
        if not ('NOTE END CONFIG DATA' in line):
            state = 'skipLine'
        else:
            print(f'\nlast configuration data line: {lnum - 2}')
            state = 'finished'
            break
    elif state == 'skipLine':
        if c0 == 'L':
            state = 'inData'
        else:
            print(f'\nlast configuration data line: {lnum - 3}')
            state = 'finished'
            break

  f.close()
  if traceFile:
    traceFile.close()

  if not correctDevice:
    print('\nJEDEC file does not match FPGA')
    print('\n  FPGA is ' + dev)
    if jedecID:
      print('\n  JEDEC identifies as "' + jedecID + '"')
    return []

  print(f'{len(data)} frames')
  print('finished reading JEDEC file')
  return data

##---------------------------------------------------------
def configure(handle, fname, dev):
  jedecData = readJedecFile(fname, dev)

  if len(jedecData) == 0:
    return

  pifglobs.pif.pifWaitUntilNotBusy(handle, -1)

  res = pifglobs.pif.pifEnableCfgInterfaceTransparent(handle)

  print('erasing configuration flash ... ', end='', flush=True)
  res = pifglobs.pif.pifEraseCfg(handle)
  print('erased')

  res = pifglobs.pif.pifInitCfgAddr(handle)

  print('programming configuration flash ... ')
  numPages = len(jedecData);
  for pageNum in range(0, numPages):
    frame = jedecData[pageNum]
    res = pifglobs.pif.pifProgCfgPage(handle, frame)
    if (pageNum % 25) == 0:
      print('.', end='', flush=True)

  print('\nprogrammed\ntransferring ...  ')

  res = pifglobs.pif.pifProgDone(handle)
  res = pifglobs.pif.pifDisableCfgInterface(handle)
  res = pifglobs.pif.pifRefresh(handle)
  print('configuration finished.')

##---------------------------------------------------------
def verify(handle, fname, dev):
  jedecData = readJedecFile(fname, dev)

  if len(jedecData) == 0:
    return

  pifglobs.pif.pifWaitUntilNotBusy(handle, -1)

  res = pifglobs.pif.pifEnableCfgInterfaceTransparent(handle)

  print('verifying configuration flash ... ')
  res = pifglobs.pif.pifInitCfgAddr(handle)
  numPages = len(jedecData);
  for pageNum in range(0, numPages) :
    res, frame = pifglobs.pif.pifReadCfgPage(handle)
    if frame != jedecData[pageNum]:
      print('\n')
      print(frame)
      print(jedecData[pageNum])
      print(f'FPGA frame {pagenum} does not match JEDEC file')
      break
    if (pageNum % 25) == 0:
      print('.', end='', flush=True)

  res = pifglobs.pif.pifDisableCfgInterface(handle)
  res = pifglobs.pif.pifRefresh(handle)
  print('\nverification finished.')

##---------------------------------------------------------
def main():
  print('====================hello==========================')
  handle = None
  jedecFile = None
  try:
    try:
      jedecFile = sys.argv[1]
    except:
      print('programfpga.py <JEDEC_File>')
      sys.exit(2)

    print('Configuration file is ' + jedecFile)

    pifglobs.pif = xo2pif.XO2pif()

    strBuf = pifglobs.pif.pifVersion()
    print(f'Using pif library version: {strBuf}\n')

    handle = pifglobs.pif.pifInit()
    dev = showDeviceID(handle)

    if dev != UNRECOGNIZED:
      showTraceID(handle)
      showUsercode(handle)
      if jedecFile:
        configure(handle, jedecFile, dev)
        verify(handle, jedecFile, dev)

  except RuntimeError as ex:
    print(ex.args)
  except:
    e = sys.exc_info()[0]
    print('\nException caught %s\n' % e)

  print('\n==================== bye ==========================')

##---------------------------------------------------------
if __name__ == '__main__':
  main()

# EOF -----------------------------------------------------------------
