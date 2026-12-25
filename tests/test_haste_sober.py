import unittest

import numpy as np

from core import movespeed


class TestSoberHaste(unittest.TestCase):
    def runner(self):
        tile = np.zeros((38, 38, 3), dtype=np.int16)
        for x, y, shade in [(23, 7, 159), (23, 10, 151), (21, 13, 145),
                            (20, 17, 137), (21, 20, 130), (11, 15, 140),
                            (31, 16, 145)]:
            tile[y, x] = shade
        tile[9, 19:28] = 154
        return tile

    def test_single_and_second_runner(self):
        runner = self.runner()[4:]
        grey = np.full_like(runner, 140)
        self.assertEqual(movespeed.haste_sober(grey), (0, False))
        self.assertEqual(movespeed.haste_sober(np.hstack([grey, runner])), (1, False))
        self.assertEqual(movespeed.haste_sober(np.hstack([runner, runner])), (1, True))

    def test_counter_animation_and_partial_occlusion(self):
        for count, mask in enumerate(movespeed._STACK_MASKS, 2):
            with self.subTest(count=count):
                tile = self.runner()
                pixels = np.array(list(f"{mask:099b}"), dtype=np.int16).reshape(11, 9)
                pixels[3, :3] ^= 1
                tile[22:33, 25:34] = pixels[:, :, None] * 235
                self.assertEqual(movespeed.stack_count(tile), count)
                self.assertEqual(movespeed.haste_sober(tile[4:]), (count, False))
