"""Model access failures; protocol-level Abort translation belongs to the Slave."""
class DeviceRejectedException(ValueError):
    pass

class SdoObjectNotFoundException(KeyError):
    def __init__(self, index, subindex=0):
        self.index, self.subindex = index, subindex
        super().__init__(f'{index:04x}:{subindex:02x}')


class SdoAbortException(ValueError):
    """A device method's precise SDO rejection, independent of drive Fault."""
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)
