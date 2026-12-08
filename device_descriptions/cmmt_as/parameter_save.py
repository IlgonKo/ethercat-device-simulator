"""CMMT 0x2005 method lifecycle; only the request thread reads/writes the OD.

File IO runs on a worker using an immutable request-time snapshot. Polling and
Control=0 writes never cancel a pending save. Completion stays latched until an
explicit reset write, regardless of the current Control byte.
"""
from concurrent.futures import ThreadPoolExecutor
import errno
from functional_model.cia402_drive.adapter.errors import SdoAbortException


class ParameterSaveMethod:
    READY, EXECUTING, ENDED, ERROR = range(4)

    def __init__(self, od, prepare, completed):
        self.od, self.prepare, self.completed = od, prepare, completed
        self.executor = None
        self.future = None

    def poll(self):
        if self.future is None or not self.future.done():
            return
        future, self.future = self.future, None
        try:
            future.result()
        except Exception as error:
            self._finish(error)
        else:
            self._finish(None)

    def _finish(self, error):
        # Publish the result before publishing its terminal status.
        code = 0 if error is None else (2004 if isinstance(error, OSError) and
            error.errno == errno.ENOSPC else 1007 if isinstance(error, ValueError) else 1)
        self.od.write_internal(0x2005, code, 4)
        self.od.write_internal(0x2005, 1 if error is None else 0, 5)
        self.od.write_internal(0x2005, self.ENDED if error is None else self.ERROR, 2)
        self.completed(error)

    def control(self, value):
        if value not in (0, 1):
            raise ValueError('Save control must be 0 (reset) or 1 (start)')
        self.poll()
        status = self.od.read(0x2005, 2)
        if value == 0:
            if status == self.EXECUTING:
                raise SdoAbortException(0x08000000, 'Cannot reset an executing save method')
            self.od.write_internal(0x2005, 0, 1)
            self.od.write_internal(0x2005, 0, 4)
            self.od.write_internal(0x2005, 0, 5)
            self.od.write_internal(0x2005, self.READY, 2)
            return
        if status != self.READY:
            # A repeated write is acknowledged without restarting or changing results.
            return
        self.od.write_internal(0x2005, 1, 1)
        self.od.write_internal(0x2005, self.EXECUTING, 2)
        try:
            if self.od.read(0x2005, 3) != 1:
                raise ValueError('Only parameter save selection 1 is supported')
            work = self.prepare()  # Capture/validate OD now; never on the worker.
            if self.executor is None:
                self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='parameter-save')
            self.future = self.executor.submit(work)
        except Exception as error:
            self._finish(error)

    def selection(self):
        self.poll()
        if self.od.read(0x2005, 2) == self.EXECUTING:
            raise SdoAbortException(0x08000000, 'Cannot change selection while saving')

    def close(self):
        if self.executor:
            # No implicit cancellation on client timeout/disconnect or shutdown.
            self.executor.shutdown(wait=True)
            self.executor = None
        self.poll()
