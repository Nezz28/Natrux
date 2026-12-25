import unittest

from core.speed_filter import SpeedFilter


class TestSpeedFilter(unittest.TestCase):
    def setUp(self):
        self.filter = SpeedFilter()
        self.messages = []

    def read(self, t, h, coconut=False, bear=False, prompt=False):
        return self.filter.update((h, coconut, False, bear, False, False),
                                  t, self.messages.append, prompt)

    def test_recover_and_increase(self):
        self.assertEqual(self.read(0, 5)[0], 5)
        self.assertEqual(self.read(.05, 10)[0], 10)
        self.assertEqual(self.read(.1, 1)[0], 10)
        self.assertEqual(self.read(.25, 1)[0], 10)
        self.assertEqual(self.read(.3, 10)[0], 10)
        self.assertEqual(len(self.messages), 1)

    def test_lower_value_must_be_consistent(self):
        self.read(0, 10)
        for t, h in [(.1, 1), (.25, 7), (.4, 7), (.54, 7)]:
            self.assertEqual(self.read(t, h)[0], 10)
        self.assertEqual(self.read(.55, 7)[0], 7)

    def test_missing_and_independent_bear(self):
        self.read(0, 10)
        self.assertEqual(self.read(.1, 0, bear=True)[3], True)
        self.assertEqual(self.read(1.99, 0)[0], 10)
        self.assertEqual(self.read(2, 0)[0:4], (0, False, False, True))
        self.assertFalse(self.read(2.11, 0)[3])

    def test_coconut(self):
        self.read(0, 8)
        self.assertFalse(self.read(.05, 8, True)[1])
        self.assertFalse(self.read(.1, 8)[1])
        self.read(.2, 8, True)
        self.read(.4, 9, True)
        self.assertEqual(self.read(.51, 10, True)[:2], (10, True))
        self.assertTrue(self.read(.6, 10)[1])
        self.read(.8, 10)
        self.assertFalse(self.read(.91, 10)[1])

    def test_gap_and_prompt_interrupt_confirmation(self):
        self.read(0, 10)
        self.read(.05, 1)
        self.assertEqual(self.read(.5, 1)[0], 10)
        self.assertEqual(self.read(.7, 1, prompt=True)[0], 10)
        self.assertEqual(self.read(.9, 1)[0], 10)
        self.assertEqual(self.read(4, 2)[0], 2)

    def test_sparse_readings_cannot_extend_an_old_stack_forever(self):
        self.read(0, 10)
        self.assertEqual(self.read(1, 2)[0], 10)
        self.assertEqual(self.read(2, 2)[0], 2)
