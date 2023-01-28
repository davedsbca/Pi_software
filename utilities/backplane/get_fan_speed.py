import sys
import time
import RPi.GPIO as GPIO

def show_usage():
    print('''usage: get_fan_speed [--continuous])
  where --continuous (optional) = show fan speed every second until ctrl-C is hit''')

continuous = False

argc = len(sys.argv)
if argc == 2:
    if sys.argv[1] != '--continuous':
        show_usage()
        sys.exit()
    continuous  = True
elif argc != 1:
    show_usage()
    sys.exit()

FAN_TACH_GPIO = 19
FAN_PULSE_PER_REV = 2

delta = 0.0
last_time = 0.0
time_sum = 0.0
history = [0.0] * 10
history_idx = -1
samples = 0
def on_falling_edge(gpio_num):
    global delta, last_time
    now = time.time()
    delta = now - last_time
    #if delta < 0.005:
    #    return
    print(delta)
    last_time = now


GPIO.setmode(GPIO.BCM)
GPIO.setup(FAN_TACH_GPIO, GPIO.IN, pull_up_down=GPIO.PUD_UP)
last_time = time.time()
GPIO.add_event_detect(FAN_TACH_GPIO, GPIO.FALLING, on_falling_edge)

time.sleep(1.0)
rpm = round(60.0 / (last_time * FAN_PULSE_PER_REV))
print(f'rpm = {rpm}')

if continuous:
    try:
        while True:
            time.sleep(1.0)
            rpm = 0 if delta == 0.0 else round(60.0 / (delta * FAN_PULSE_PER_REV))
            print(f'rpm = {rpm}')
    except KeyboardInterrupt:
        pass

GPIO.cleanup()
