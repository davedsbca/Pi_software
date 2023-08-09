import subprocess
import time

start = time.time()
result = subprocess.run(['/usr/bin/chronyc', '-nc', 'tracking'], capture_output=True, text=True).stdout.split(',')
system_time_offset = float(result[4])
root_delay = float(result[10])
root_dispersion = float(result[11])
clock_error = abs(system_time_offset) + root_dispersion + (0.5 * root_delay)
end = time.time()
print(f'{clock_error=} time={end - start:3.9f}')
