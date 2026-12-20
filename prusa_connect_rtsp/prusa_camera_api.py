"""Prusa Camera Service v1 API transport for the Home Assistant RTSP bridge."""
import requests

API_ROOT = "https://camera-service.prusa3d.com/v1"
USER_AGENT = "PrusaConnectRTSPHA/1.4.0"
MAX_JPEG_BYTES = 1_000_000
TRIGGER_SCHEMES = {10: "TEN_SEC", 30: "THIRTY_SEC", 60: "SIXTY_SEC", 600: "TEN_MIN"}


def camera_info_payload(name, upload_interval):
    """Build only fields allowed by the strict Camera Service v1 schema.

    The API lacks a general RTSP camera type. WEB is used for this software
    gateway, not as a claim about the physical RTSP camera's hardware.
    """
    if upload_interval not in TRIGGER_SCHEMES:
        raise ValueError("upload_interval must be one of 10, 30, 60 or 600 seconds")
    return {
        "config": {
            "name": name[:32] or "RTSP camera",
            "trigger_scheme": TRIGGER_SCHEMES[upload_interval],
        },
        "features": ["snapshot"],
        "device": {
            "type": "WEB",
            "firmware_version": "1.4.0",
            "hardware_version": "RTSP bridge v1",
            "manufacturer": "Community",
            "model": "Home Assistant RTSP bridge",
        },
    }


class PrusaCameraService:
    def __init__(self, token, fingerprint):
        self.headers = {
            "Token": token,
            "Fingerprint": fingerprint,
            "User-Agent": USER_AGENT,
        }

    def register(self, name, upload_interval):
        headers = dict(self.headers, **{"Content-Type": "application/json"})
        return requests.put(
            f"{API_ROOT}/camera-info",
            json=camera_info_payload(name, upload_interval),
            headers=headers,
            timeout=30,
        )

    def upload(self, jpeg_bytes):
        if not jpeg_bytes:
            raise ValueError("Refusing to upload an empty JPEG")
        if len(jpeg_bytes) > MAX_JPEG_BYTES:
            raise ValueError(f"JPEG exceeds the {MAX_JPEG_BYTES}-byte limit")
        headers = dict(self.headers, **{
            "Content-Type": "image/jpeg",
            "Content-Length": str(len(jpeg_bytes)),
            "Connection": "close",
        })
        return requests.put(
            f"{API_ROOT}/snapshot",
            data=jpeg_bytes,
            headers=headers,
            timeout=30,
        )
