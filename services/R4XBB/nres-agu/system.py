from __future__ import annotations
from datetime import datetime

from fpga import FPGAInterface
from version import NRESAGU_SOFTWARE_VERSION

# system SPI commands
SPI_COMMAND_GET_FPGA_VERSION = bytes(b'\x80\x00\x00\x00\x00')


class System:
    __instantiation_key = object()
    _spi = None
    _system = None

    def __init__(self, key: object):
        if key != System.__instantiation_key:
            raise TypeError('System instantiation prohibited; use factory method get_system')
        self.software_version = NRESAGU_SOFTWARE_VERSION

    @classmethod
    def get_system(cls, fpga: FPGAInterface) -> System:
        cls._fpga = fpga
        cls._system = System(cls.__instantiation_key)
        return cls._system

    def get_current_status(self, status_dict: dict) -> dict:
        status_dict['software'] = self.software_version
        with System._fpga.lock:
            response = System._fpga.xfer(SPI_COMMAND_GET_FPGA_VERSION)
        status_dict['firmware'] = f'{response[2]}.{response[3]}.{response[4]}'
        status_dict['time'] = datetime.utcnow().strftime('%a %d %b %H:%M:%S UTC %Y')
        with open('/proc/uptime') as proc_file:
            seconds = int(float(proc_file.readline().split()[0]))
        days = seconds // 86400
        seconds -= days * 86400
        hours = seconds // 3600
        seconds -= hours * 3600
        minutes = seconds // 60
        seconds -= minutes * 60
        status_dict['uptime'] = f'{days}d {hours}h {minutes}m {seconds}s'
        with open('/proc/meminfo') as proc_file:
            meminfo = dict(x.strip().split(None, 1) for x in proc_file)
        status_dict['mem_total'] = int(meminfo['MemTotal:'][:-3])
        status_dict['mem_free'] = int(meminfo['MemFree:'][:-3])
        status_dict['mem_avail'] = int(meminfo['MemAvailable:'][:-3])
        status_dict['swap_total'] = int(meminfo['SwapTotal:'][:-3])
        status_dict['swap_free'] = int(meminfo['SwapFree:'][:-3])
        with open('/proc/loadavg') as proc_file:
            loadavg = proc_file.readline().split()
        status_dict['load_avg_1m'] = float(loadavg[0])
        status_dict['load_avg_5m'] = float(loadavg[1])
        status_dict['load_avg_15m'] = float(loadavg[2])
        with open('/sys/class/thermal/thermal_zone0/temp') as proc_file:
            cpu_temp = proc_file.readline()
        status_dict['cpu_temp'] = float(cpu_temp) / 1000
        return status_dict
