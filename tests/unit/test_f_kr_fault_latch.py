"""TD-003: retained Python state machine matches the native Fault contract."""
import unittest
from functional_model.cia402_drive.behaviour_model.f_kr_cmmt.state_machine import (
    CiA402StateMachine, CiA402State)
from tests.reference.state_machine import CiA402StateMachine as Reference
from tests.reference.state_machine import CiA402State as ReferenceState


class FKrFaultLatchTests(unittest.TestCase):
    def test_all_uint16_commands_require_explicit_fault_reset(self):
        machine = CiA402StateMachine()
        for word in range(65536):
            machine.state = CiA402State.FAULT
            machine.process(word)
            expected = 0x40 if word & 0x80 else 8
            self.assertEqual(machine.get_statusword(), expected, hex(word))

    def test_all_nonfault_transitions_remain_identical_to_frozen_reference(self):
        current, old = CiA402StateMachine(), Reference()
        for state in CiA402State:
            if state == CiA402State.FAULT:
                continue
            for word in range(65536):
                current.state, old.state = state, ReferenceState[state.name]
                current.process(word)
                old.process(word)
                self.assertEqual(current.state.name, old.state.name, (state.name, hex(word)))

    def test_reset_requires_normal_preparation_and_explicit_enable(self):
        machine = CiA402StateMachine()
        machine.state = CiA402State.FAULT
        for word, expected in [(0,8),(15,8),(0x80,0x40),(0,0x40),(15,0x40),
                               (6,0x21),(7,0x23),(15,0x27),(7,0x23),(6,0x21),(0,0x40)]:
            machine.process(word)
            self.assertEqual(machine.get_statusword(), expected)
