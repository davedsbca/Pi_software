MOVING_COUNT = 2


class Filterwheel:
    _filterwheels = None

    def __init__(self, positions, temperature, humidity):
        self.filter_positions = positions
        self._moving = 0
        self._position = 0
        self._temperature = temperature
        self._humidity = humidity

    @classmethod
    def get_filterwheels(cls, pmd, pmd_lock, spi, spi_lock):
        cls._filterwheels = [Filterwheel(14, 23.0, 50.0), Filterwheel(10, 22.5, 49.8)]
        return cls._filterwheels

    @classmethod
    def _is_motion_conflict(cls, move_list):
        move_list_copy = move_list.copy()
        conflict = False
        for fw_id, move in enumerate(move_list_copy):
            if move:
                if cls._filterwheels[fw_id]._moving:
                    conflict = True
                else:
                    move_list_copy[fw_id] = False
        if conflict:
            move_list[:] = move_list_copy
        return conflict

    def get_position(self):
        if self._moving:
            self._moving -= 1
            return 808
        return self._position

    def get_environment(self):
        return self._temperature, self._humidity

    def get_status(self):
        if self._moving:
            self._moving -= 1
            return 808, self._temperature, self._humidity
        return self._position, self._temperature, self._humidity

    def home(self):
        if self._moving:
            return False
        self._moving = MOVING_COUNT
        self._position = 0
        return True

    def stop(self):
        self._moving = 0
        self._position = -1

    def change_position(self, position, bidirectionally=False):
        if self._moving:
            return False
        if self._position != position:
            self._moving = MOVING_COUNT
            self._position = position
        return True

    @classmethod
    def home_or_stop_all(cls, home_list):
        if cls._is_motion_conflict(home_list):
            return False
        for fw, home in zip(cls._filterwheels, home_list):
            if home:
                fw._moving = MOVING_COUNT
                fw._position = 0
            else:
                fw._moving = 0
        return True

    @classmethod
    def position_or_stop_all(cls, position_list, bidirectional_list):
        move_list = [position != -1 for position in position_list]
        if cls._is_motion_conflict(move_list):
            return False
        for fw, position in zip(cls._filterwheels, position_list):
            if position != -1:
                if fw._position != position:
                    fw._moving = MOVING_COUNT
                    fw._position = position
            else:
                fw._moving = 0
                fw._position = -1
        return True
