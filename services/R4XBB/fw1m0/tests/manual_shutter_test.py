import json
import requests
import time
import logging
import argparse
from statistics import mean, stdev


_log = logging.getLogger(__name__)
logging.basicConfig(level=getattr(logging, 'INFO'),
                    format='%(asctime)s.%(msecs).03d %(levelname)7s: %(module)20s: %(message)s')

def shutterexpose (host, exptime):
    time.sleep (1)
    beforeopen = getShutterPosition(fws)
    response = requests.put(f'http://{host}/shutter/exposure', json={'shutter': {'exposure': {'duration': exptime, 'light': True }}}).text
    json.loads(response)
    time.sleep (1)
    duringopen = getShutterPosition(fws)
    time.sleep (exptime)
    afteropen = getShutterPosition(fws)
    _log.info (f"Shutter position after close before, open, after close: {beforeopen:6.1f} {duringopen:6.1f} {afteropen:6.1f}")
    return beforeopen, duringopen, afteropen

def shutterhome(host):
    return json.loads(requests.put(f'http://{host}/shutter/homing', json={'shutter': {'homing': True}}).text)

def getfwsstatus(host):
    return json.loads(requests.get(f'http://{host}/status').text)

def getShutterPosition (host):
    return json.loads(requests.get(f'http://{host}/shutter/position').text)['shutter']['position']


parser = argparse.ArgumentParser(description="Stress test LCO 1 meter FWS shutter")
parser.add_argument('host', help="hostname for 1 meter fws controller, e.g., fws.1m0a.doma.bpl.lco.gtn")
parser.add_argument('-n', default = 1000,  type=int, help="Number of iterations, deafults to 1000")
parser.add_argument('-o', default=-89,  type=float, help="Shutter open position")
parser.add_argument('-c', nargs = 2, type = float, default=[-219,1],  help="Shutter closed positions")

args = parser.parse_args()
fws = args.host

POSITION_OPEN = args.o
POSITION_CLOSED_1 = args.c[0]
POSITION_CLOSED_2 = args.c[1]
trials = args.n


status = getfwsstatus(fws)

version = status['software']

print(f'Connected to {fws}, software version {version}\n')

#print ("Homing shutter")
#print (shutterhome(fws))

afterOKs = []
duringOKs = []
after1 = []
after2 = []
open = []

for iteration in range(trials):

    before, during, after = shutterexpose(fws, 5.0)
    duringOK = (abs(during - (POSITION_OPEN) ) < 5)
    afterOK = (abs(after - (POSITION_CLOSED_1) ) < 5) or (abs(after - (POSITION_CLOSED_2) ) < 5)
    afterOKs.append(afterOK)
    duringOKs.append(duringOK)
    _log.info(f"Positions OK: {duringOK} {afterOK}")
    if after < POSITION_OPEN:
        after1.append(after)
    else:
        after2.append(after)
    open.append(during)

    if (len(duringOKs) > 0) and (len(after1) > 1) and (len(after2) > 1):
        duringOKrate = sum(duringOKs) / len(duringOKs)
        afterOKrate = sum(afterOKs) / len(afterOKs)
        _log.info(f"Success rates open, closed: {duringOKrate:6.4f} {afterOKrate:6.4f} after {len(duringOKs)} iterations")
        _log.info(f"Closed Position 1: {mean(after1):6.1f} +/- {stdev(after1):5.2f}")
        _log.info(f"Closed Position 2: {mean(after2):6.1f} +/- {stdev(after2):5.2f}")
        _log.info(f"Open Position    : {mean(open):6.1f} +/- {stdev(open):5.2f}")
