import pathlib
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "prusa_connect_rtsp"))
from rotation import Rotation


class RotationTests(unittest.TestCase):
    def test_modes(self):
        for mode in ("LOCAL", "PRUSA"):
            for angle in (0, 90, 180, 270):
                with self.subTest(mode=mode, angle=angle):
                    cv = Mock()
                    frame = object()
                    rotation = Rotation(mode, angle)
                    result = rotation.apply(frame, cv)
                    self.assertEqual(rotation.prusa_angle, angle if mode == "PRUSA" else 0)
                    if mode == "LOCAL" and angle:
                        code = {90: cv.ROTATE_90_CLOCKWISE, 180: cv.ROTATE_180,
                                270: cv.ROTATE_90_COUNTERCLOCKWISE}[angle]
                        cv.rotate.assert_called_once_with(frame, code)
                        self.assertIs(result, cv.rotate.return_value)
                    else:
                        cv.rotate.assert_not_called()
                        self.assertIs(result, frame)

    def test_invalid(self):
        for mode, angle in (("INVALID", 0), ("LOCAL", 45)):
            with self.assertRaises(ValueError):
                Rotation(mode, angle)
