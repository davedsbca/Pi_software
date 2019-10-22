# findfpga.py
# Copyright 2019 LCOGT, Inc.
#
# Creative Commons Attribution-ShareAlike 3.0 License (Unported)
# https://creativecommons.org/licenses/by-sa/3.0/us/legalcode
#
# Attibution:
# Renamed and modified from Bugblat PIF_2 board firmware/software bundle file piffind.py
# Copyright (c) Tim 2013
# https://www.bugblat.com/products/pif/index.html
# https://github.com/bugblat/pif2

# import ptvsd
# ptvsd.enable_attach('moi')
# import rpdb2
# rpdb2.start_embedded_debugger('pw')

import sys, pifglobs, xo2pif
from pifglobs import *

##---------------------------------------------------------
def showDeviceID(handle):

  dw = 0xdeadbeef
  res, dw = pifglobs.pif.pifGetDeviceIdCode(handle, dw)
  if (res == 0):
    print("\nread ID code failed\n")
    return "failed"

  deviceID = dw
  print('XO2 Device ID: %08x' % deviceID) ,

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
    print(" - device is an " + s)
  else:
    print(" - unrecognised ID!")

  return s;

##---------------------------------------------------------
def main():
  print("================= pif find ========================")
  handle = None
  ## tmp = int(input('type some num: '))  ## debugger process pause

  try:
    pifglobs.pif = xo2pif.XO2pif()

    strBuf = pifglobs.pif.pifVersion()
    print('Using pif library version: %s\n' % strBuf)

    handle = pifglobs.pif.pifInit()
    dev = showDeviceID(handle)

  except:
    e = sys.exc_info()[0]
    print("\nException caught %s\n" % e)

  if handle:
    pifglobs.pif.pifClose(handle)
  print("\n==================== bye ==========================")

##---------------------------------------------------------
if __name__ == '__main__':
  main()

# EOF -----------------------------------------------------------------
