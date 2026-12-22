"""SDO-only shared object. Do not put it in a drive or station PDO map."""
from .clock import UNITY
from .manager import State

INDEX = 0x5F00
FIELDS = ('Number of Entries', 'Requested Ratio', 'Applied Ratio',
          'Available Ratio', 'Achieved Ratio', 'Status')
WIDTH = (1, 4, 4, 4, 4, 2)
INITIAL = (5, UNITY, UNITY, 0, 0, State.NOT_READY)


def entries():
    for sub, (name, width, value) in enumerate(zip(FIELDS, WIDTH, INITIAL, strict=True)):
        yield dict(index=INDEX, subindex=sub, name=name, bits=width*8,
                   type={1:'USINT', 2:'UINT', 4:'UDINT'}[width],
                   access='rw' if sub == 1 else 'ro', rx=False, tx=False,
                   initial=value.to_bytes(width, 'little').hex())


def abort(code, message):
    return dict(error=dict(kind='sdo_abort', code=code, message=message))


def dispatch(manager, request):
    sub = request['subindex']
    if type(sub) is not int or not 0 <= sub < len(WIDTH):
        return abort(0x06090011, 'Unknown Time Gear subindex')
    if request['op'] == 'read':
        values = INITIAL if manager is None else (
            5, manager.requested, manager.clock.applied, manager.available,
            manager.performance.achieved, manager.state)
        return dict(data=values[sub].to_bytes(WIDTH[sub], 'little').hex())
    if sub != 1:
        return abort(0x06010002, 'Read-only Time Gear field')
    raw = bytes.fromhex(request['data'])
    if len(raw) != WIDTH[sub]:
        return abort(0x06070010, 'Expected UINT32')
    if manager is None:
        return abort(0x08000022, 'No external model clock')
    try:
        manager.request(int.from_bytes(raw, 'little'))
    except ValueError as exc:
        return abort(0x06090030, str(exc))
    except RuntimeError as exc:
        return abort(0x08000022, str(exc))
    return {}
