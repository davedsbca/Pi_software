import json


def load_currents() -> dict:
    with open('currents.conf', 'r') as config_file:
        config = json.load(config_file)
    return config


def save_currents(config: dict) -> None:
    with open('currents.conf', 'w') as config_file:
        json.dump(config, config_file, indent=2)


def get_run_current(axis: int) -> float:
    config = load_currents()
    return config['axes'][axis]['axis']['settings']['run_current']


def set_run_current(axis: int, amps: float) -> None:
    config = load_currents()
    config['axes'][axis]['axis']['settings']['run_current'] = amps
    save_currents(config)


def get_hold_current(axis: int) -> float:
    config = load_currents()
    return config['axes'][axis]['axis']['settings']['hold_current']


def set_hold_current(axis: int, amps: float) -> None:
    config = load_currents()
    config['axes'][axis]['axis']['settings']['hold_current'] = amps
    save_currents(config)
