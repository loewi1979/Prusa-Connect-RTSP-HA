import threading
import requests
from requests.auth import HTTPDigestAuth

def fetch_state(url, username="", password="", api_key=""):
    auth = HTTPDigestAuth(username, password) if username and not api_key else None
    headers = {"X-Api-Key": api_key} if api_key else {}
    try:
        response = requests.get(url.rstrip("/") + "/api/v1/status",
                                auth=auth, headers=headers, timeout=3,
                                allow_redirects=False)
        if response.status_code != 200:
            return "UNKNOWN", f"HTTP {response.status_code}"
        state = response.json().get("printer", {}).get("state")
        return (state.upper(), "") if isinstance(state, str) and state else ("UNKNOWN", "missing printer state")
    except (requests.RequestException, ValueError, AttributeError):
        return "UNKNOWN", "local status unavailable"

def effective_interval(state, normal, ready):
    return max(normal, ready) if state in ("READY", "IDLE") else normal

class PrinterMonitor:
    def __init__(self, url, username, password, api_key, interval):
        self.state = "UNKNOWN"
        self.stop_event = threading.Event()
        self.args = (url, username, password, api_key)
        self.interval = interval
        self.thread = None

    def start(self):
        if self.args[0]:
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()

    def run(self):
        previous = None
        while not self.stop_event.is_set():
            state, reason = fetch_state(*self.args)
            self.state = state
            if (state, reason) != previous:
                print(f"Printer status: {state}" + (f" ({reason})" if reason else ""))
                previous = (state, reason)
            self.stop_event.wait(self.interval)

    def stop(self):
        self.stop_event.set()
