import sys
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "prusa_connect_rtsp"))
from printer_status import effective_interval, fetch_state

class PrinterStatusTests(unittest.TestCase):
    def test_intervals(self):
        for state in ("READY", "IDLE"):
            self.assertEqual(effective_interval(state, 10, 300), 300)
            self.assertEqual(effective_interval(state, 600, 300), 600)
        for state in ("FINISHED", "PAUSED", "UNKNOWN", "ERROR", "STOPPED"):
            self.assertEqual(effective_interval(state, 10, 300), 300)
        self.assertEqual(effective_interval("PRINTING", 10, 300), 10)
        self.assertEqual(effective_interval("UNKNOWN", 10, 300, False), 10)
        self.assertEqual(effective_interval("FINISHED", 30, 300, True), 300)

    def test_mqtt_intervals(self):
        self.assertEqual(effective_interval("PRINTING", 30, 300), 30)
        for state in ("READY", "FINISHED", "UNKNOWN", "PAUSED"):
            self.assertEqual(effective_interval(state, 30, 300), 300)
        self.assertEqual(effective_interval("UNKNOWN", 30, 300, False), 30)
        self.assertEqual(effective_interval("READY", 600, 300), 600)

    @patch("printer_status.requests.get")
    def test_status(self, get):
        get.return_value = Mock(status_code=200)
        get.return_value.json.return_value = {"printer": {"state": "READY"}}
        self.assertEqual(fetch_state("http://printer", api_key="key"), ("READY", ""))
        self.assertEqual(get.call_args.kwargs["headers"], {"X-Api-Key": "key"})
        get.return_value.status_code = 401
        self.assertEqual(fetch_state("http://printer")[0], "UNKNOWN")
