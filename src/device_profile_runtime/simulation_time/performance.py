"""Keep rate estimation separate from the sent-target deadline check."""
from collections import deque

from .clock import STEP_NS, UNITY

DELAY_NS = 100_000_000
WINDOW_NS = 1_000_000_000
UPDATE_NS = 100_000_000


class Performance:
    def __init__(self):
        self.history = deque()
        self.samples = deque()
        self.warning_since = None
        self.achieved = 0
        self.cost_us = 0
        self.due = 0

    def sent(self, now, target):
        self.history.append((now, target))

    def observe(self, now, completed, execution_us, *, changed=False):
        if changed or not self.samples:
            self.samples.clear()
            self.due = now + UPDATE_NS
            self.achieved = self.cost_us = 0
        self.samples.append((now, completed, execution_us))
        while len(self.samples) > 1 and self.samples[1][0] <= now - WINDOW_NS:
            self.samples.popleft()
        if now >= self.due:
            begin, base, cost = self.samples[0]
            self.achieved = min(0xffffffff, (completed - base) * STEP_NS * UNITY // (now - begin))
            self.cost_us = execution_us - cost
            self.due += ((now - self.due) // UPDATE_NS + 1) * UPDATE_NS

        # Retain the last qualifying send across skipped exchanges and ratio changes.
        while len(self.history) > 1 and self.history[1][0] <= now - DELAY_NS:
            self.history.popleft()
        if (self.history and self.history[0][0] <= now - DELAY_NS
                and completed < self.history[0][1]):
            if self.warning_since is None:
                self.warning_since = now
            return now - self.warning_since >= WINDOW_NS
        self.warning_since = None
        return False
