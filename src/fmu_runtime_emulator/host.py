"""Link the RF-026 external endpoint to a single owner of the model instances."""
from enum import IntEnum
import logging
from threading import Event, Thread

from .communication import Command, Runtime, Status
from .simulation_runtime import Cancelled, Simulation

LOG = logging.getLogger(__name__)


class Failure(IntEnum):
    BENCHMARK = 1
    INITIALIZE = 2
    STEP = 3
    CANCEL = 4


class Host:
    """RX, periodic TX and model work run independently. Only poll() calls FMI."""

    def __init__(self, specs, *, watchdog_ms=500, simulation=Simulation):
        specs = tuple(specs)
        self.sim = simulation(specs)
        self.link = Runtime([(s.name, s.interface) for s in specs],
                            self.sim.simulation_id, watchdog_ms=watchdog_ms)
        self.stop = Event()
        self.session = 0
        self.sender = None
        self.failure = None
        self.retained = False
        self.ever_running = False

    def open(self, address=("127.0.0.1", 0)):
        bound = self.link.open(address)
        self.sender = Thread(target=self._transmit, name="M3-UDP-transmit")
        self.sender.start()
        return bound

    def _transmit(self):
        while not self.stop.wait(.008):
            self.link.cycle()

    def _connected(self, sid):
        with self.link.lock:
            self.link.tick()
            return not self.stop.is_set() and self.link.session == sid

    def _attach(self, sid, names):
        # A new UDP session never inherits the old target or authorizes motion.
        # The communication endpoint has dropped RUNNING. A retained model
        # is frozen until the client validates it and explicitly sends START.
        sim, link = self.sim, self.link
        if not sim.failed and (sim.trial or (sim.step and set(sim.names) != set(names))):
            sim.initialize()
            self.retained = False
        sim.select(names)
        with link.lock:
            if not self._connected(sid):
                return
            link.simulation_id = sim.simulation_id
            link.publish(sid, sim.rows, sim.step, sim.elapsed_us)
            self.session = sid
            if sim.failed or sim.interrupted:
                link.fail(sid, Failure.STEP)
            elif self.retained:
                link.retained(sid)
            else:
                link.cycle()

    def _execute(self, job):
        sim, link = self.sim, self.link
        if job.command == Command.BENCHMARK:
            elapsed = sim.benchmark(job.steps, lambda: not self._connected(job.session))
            link.finish(job, elapsed_us=elapsed)
        else:
            recovering = bool(link.error or sim.failed or sim.interrupted)
            if link.error:
                sim.failed = True
            initial = sim.initialize()
            if recovering:
                sim.cancel_motion()
            self.retained = self.ever_running = False
            self.failure = None
            # Publish generation, zero counters and initial feedback together.
            with link.lock:
                if self._connected(job.session) and link.job is job:
                    link.simulation_id = sim.simulation_id
                    link.finish(job, initial_rows=initial)

    def poll(self):
        link, sim = self.link, self.sim
        with link.lock:
            link.tick()
            sid = link.session
            lost = self.session and sid != self.session
            attaching = bool(sid and sid != self.session)
            withdraw = link.withdrawn
            names = tuple(link.outputs.names) if attaching else None
            image = link.latest
            status = link.status
            job = None if not sid or attaching else link.take_job()
        code = Failure.INITIALIZE
        try:
            if lost or withdraw:
                if lost:
                    self.session = 0
                if (self.ever_running or withdraw) and not (sim.failed or sim.trial or sim.interrupted):
                    code = Failure.CANCEL
                    sim.cancel_motion()
                    self.retained = True
                self.ever_running = False
                if withdraw:
                    link.retained(sid)
                    return True
            if not sid:
                return False
            if attaching:
                self._attach(sid, names)
                return True
            if status == Status.FAULT:
                return False
            if job:
                if job.command == Command.BENCHMARK:
                    code = Failure.BENCHMARK
                self._execute(job)
                return True
            if status != Status.RUNNING or image is None or image.session != sid:
                return False
            code = Failure.STEP
            self.ever_running = True
            self.retained = False
            return sim.advance(image.step, image.rows,
                               lambda *args: link.publish(sid, *args))
        except Cancelled:
            return False
        except Exception as exc:
            if code in (Failure.CANCEL, Failure.STEP, Failure.INITIALIZE):
                sim.failed = True
            self.failure = (code, str(exc))
            LOG.error("simulation failure %s: %s", code.name, exc)
            if attaching:
                # Stop retrying a failed load on every poll. Retain the last
                # coherent image for the fault report, never a partial set.
                with link.lock:
                    if self._connected(sid):
                        self.session = sid
                        link.publish(sid, tuple(sim.outputs[n] for n in names), sim.step, sim.elapsed_us)
            link.fail(sid, code)
            return False

    def serve(self):
        while not self.stop.is_set():
            if not self.poll():
                self.stop.wait(.0005)

    def close(self):
        self.stop.set()
        if self.sender:
            self.sender.join()
        self.link.close()
        self.sim.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
