"""Offline regression tests for Prusa Camera Service v1 requests."""
import pathlib
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "prusa_connect_rtsp"))
from prusa_camera_api import (
    API_ROOT, MAX_JPEG_BYTES, PrusaCameraService, camera_info_payload, parse_upload_interval,
)


class CameraServiceTests(unittest.TestCase):
    def test_supported_intervals(self):
        for seconds, scheme in [(10, "TEN_SEC"), (30, "THIRTY_SEC"),
                                (60, "SIXTY_SEC"), (600, "TEN_MIN")]:
            with self.subTest(seconds=seconds):
                self.assertEqual(camera_info_payload("Printer", seconds)
                                 ["config"]["trigger_scheme"], scheme)

    def test_parse_upload_interval(self):
        for seconds in (10, 30, 60, 600):
            for value in (seconds, str(seconds), f"{seconds}s"):
                self.assertEqual(parse_upload_interval(value), seconds)
        for value in ("5s", "20s", "10ss", "", None):
            with self.assertRaises(ValueError):
                parse_upload_interval(value)

    def test_metadata(self):
        for kind in ("WEB", "ESP32", "Buddy3D", "LINK", "INTERNAL"):
            data = camera_info_payload("Printer", 10, camera_type=kind,
                                       rotation=90, resolution=(1920, 1080))
            self.assertEqual(data["device"]["type"], kind)
            self.assertEqual(data["config"]["rotation"], 90)
            self.assertEqual(data["config"]["resolution"], {"width": 1920, "height": 1080})

    def test_unsupported_interval_rejected(self):
        for seconds in (5, 20, 300):
            with self.assertRaises(ValueError):
                camera_info_payload("Printer", seconds)

    def test_camera_info_v1_schema(self):
        data = camera_info_payload("A" * 50, 30)
        self.assertEqual(set(data), {"config", "device", "features"})
        self.assertEqual(len(data["config"]["name"]), 32)
        self.assertEqual(data["device"]["type"], "LINK")
        self.assertTrue(data["device"]["firmware_version"])
        self.assertTrue(data["device"]["hardware_version"])

    @patch("prusa_camera_api.requests.put")
    def test_registration_request(self, put):
        PrusaCameraService("a" * 20, "f" * 40).register("MK4S", 30)
        args, kwargs = put.call_args
        self.assertEqual(args[0], API_ROOT + "/camera-info")
        self.assertEqual(kwargs["headers"]["Token"], "a" * 20)
        self.assertEqual(kwargs["headers"]["Fingerprint"], "f" * 40)
        self.assertIn("User-Agent", kwargs["headers"])
        self.assertEqual(kwargs["json"]["config"]["name"], "MK4S")

    @patch("prusa_camera_api.requests.put")
    def test_snapshot_request(self, put):
        body = bytes([255, 216, 1, 2, 255, 217])
        PrusaCameraService("a" * 20, "f" * 40).upload(body)
        args, kwargs = put.call_args
        self.assertEqual(args[0], API_ROOT + "/snapshot")
        self.assertEqual(kwargs["data"], body)
        self.assertEqual(kwargs["headers"]["Content-Type"], "image/jpeg")
        self.assertEqual(kwargs["headers"]["Content-Length"], str(len(body)))

    @patch("prusa_camera_api.requests.put")
    def test_large_image_rejected_before_network(self, put):
        with self.assertRaises(ValueError):
            PrusaCameraService("a" * 20, "f" * 40).upload(b"x" * (MAX_JPEG_BYTES + 1))
        put.assert_not_called()


if __name__ == "__main__":
    unittest.main()
