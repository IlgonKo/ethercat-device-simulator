"""Map preset identities to wrappers, never to device addresses."""
from .analog_delay import AnalogDelay
from .copley_drive_sim import Copley
from .f_kr_cmmt import FKr
from .pneumatic_cylinder import Cylinder

WRAPPERS = {
    "f_kr_cmmt": FKr,
    "copley_drive_sim": Copley,
    "pneumatic_double_acting": Cylinder,
    "analog_delay": AnalogDelay,
}


def create(spec):
    return WRAPPERS[spec.model](spec)
