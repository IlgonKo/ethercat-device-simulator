import time
from functional_model.ipc.server import dispatch_request


def wait_save(model, expected=2, timeout=3):
    deadline = time.monotonic() + timeout
    while True:
        response = dispatch_request(model, dict(op='read', index=0x2005, subindex=2))
        status = int.from_bytes(bytes.fromhex(response['data']), 'little')
        if status in (2, 3):
            assert status == expected, (status, expected)
            return status
        if time.monotonic() >= deadline:
            raise AssertionError('Save method did not reach terminal status')
        time.sleep(.001)
