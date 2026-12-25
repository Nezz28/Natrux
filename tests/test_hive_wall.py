import unittest
from unittest.mock import Mock, call

from core.macro import Engine


class HiveWallTests(unittest.TestCase):
    def setUp(self):
        self.engine = Mock(spec=Engine)
        self.engine.cfg = {"key_delay": 32}
        self.engine.k.side_effect = {"rot_right": "R", "zoom_out": "Z"}.__getitem__
        self.engine.vision = Mock()
        self.engine.log = Mock()
        self.engine.vision.honeycomb.side_effect = lambda score: score
        self.engine.face_hive_wall.side_effect = lambda: Engine.face_hive_wall(self.engine)
        self.engine.set_hive_camera_direction_natro.return_value = False

    def orient(self, *frames):
        self.engine._frame_after_turn.side_effect = frames
        return Engine.set_hive_camera_direction(self.engine, 4)

    def test_initial_view_wins(self):
        self.assertTrue(self.orient(0.22, 0.0))
        self.assertEqual(self.engine._frame_after_turn.call_args_list, [call(None), call(0.22)])
        self.assertEqual(self.engine.send_keys.call_args_list,
                         [call("{R 4}"), call("{R 4}"), call("{Z 5}", 32)])
        self.engine.set_hive_camera_direction_natro.assert_not_called()

    def test_opposite_view_wins(self):
        self.assertTrue(self.orient(0.18, 0.29))
        self.assertEqual(self.engine.send_keys.call_args_list, [call("{R 4}"), call("{Z 5}", 32)])
        self.engine.set_hive_camera_direction_natro.assert_not_called()

    def test_minimum_signal(self):
        self.assertTrue(self.orient(0.0, 0.03))

    def test_fallback_starts_from_original_orientation(self):
        for frames, turns in [((0.02, 0.0), 2), ((0.22, 0.225), 2),
                              ((0.1, 0.1), 2), ((None,), 0), ((0.22, None), 2)]:
            with self.subTest(frames=frames):
                self.engine.reset_mock()
                self.assertFalse(self.orient(*frames))
                actions = [c for c in self.engine.method_calls
                           if c[0] in ("send_keys", "set_hive_camera_direction_natro")]
                self.assertEqual(actions, [call.send_keys("{R 4}")] * turns
                                 + [call.set_hive_camera_direction_natro(4)])
