import time
import weakref

import RPi.GPIO as GPIO

class Fan_tach:
    """Represents a fan tachometer
    """
    _in_callback = False
    _tachs = {}

    def __init__(self, gpio_num: int, pulse_per_rev: int, samples_to_average: int):
        if gpio_num in Fan_tach._tachs:
            raise ValueError('A Fan_tach instance for this GPIO already exists')
        if samples_to_average <= 0:
            raise ValueError('samples_to_average must be a positive integer')
        if not Fan_tach._tachs:
            GPIO.setmode(GPIO.BCM)
        Fan_tach._tachs[gpio_num] = self
        self._gpio_num = gpio_num
        self._pulse_per_rev = pulse_per_rev
        self._max_samples = samples_to_average
        self._time_sum = 0.0
        self._samples = 0
        self._history = [0.0] * samples_to_average
        self._index = -1
        GPIO.setup(gpio_num, GPIO.IN, pull_up_down=GPIO.PUD_UP)
        self._enabled = True
        self._last_time = time.time()
        GPIO.add_event_detect(gpio_num, GPIO.FALLING, Fan_tach._on_falling_edge)
        weakref.finalize(self, Fan_tach._shutdown_tach, gpio_num)

    def _measure_interval(self) -> None:
        """Record time interval between fan tach pulses in preparation for calculating
           running average of N samples
        """
        now = time.time()
        delta = now - self._last_time
        if delta < 0.005:
            return
        index = self._index + 1
        if index >= self._max_samples:
            index = 0
        self._time_sum = self._time_sum - self._history[index] + delta
        self._history[index] = delta
        if self._samples < self._max_samples:
            self._samples += 1
        self._index = index
        self._last_time = now

    @staticmethod
    def _on_falling_edge(gpio_num: int) -> None:
        """Callback on fan pulse detected
        """
        if Fan_tach._in_callback:
            return
        Fan_tach._in_callback = True
        self = Fan_tach._tachs[gpio_num]
        if self._enabled:
            self._measure_interval()
        Fan_tach._in_callback = False

    @staticmethod
    def _shutdown_tach(gpio_num: int) -> None:
        """Releases all system resources used by fan tach
        """
        GPIO.remove_event_detect(gpio_num)
        del Fan_tach._tachs[gpio_num]
        if not Fan_tach._tachs:
            GPIO.cleanup()

    def reset(self) -> None:
        """Clear time interval sample cache and reset tachometer
        """
        self._enabled = False
        while Fan_tach._in_callback:
            time.sleep(0.001)
        self._samples = 0
        self._index = -1
        self._time_sum = 0.0
        for i in range(self._max_samples):
            self._history[i] = 0.0
        self._last_time = time.time()
        self._enabled = True
    
    def get_rpm(self) -> int:
        """Calculate and return current speed of fan

        :return: fan speed in revolutions per minute
        """
        if self._time_sum == 0.0:
            return 0
        return round(60.0 * self._samples / (self._time_sum * self._pulse_per_rev))
