# Home Assistant Add-on: Prusa Connect RTSP Camera

[![Open your Home Assistant instance and show the add add-on repository dialog](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Floewi1979%2FPrusa-Connect-RTSP-HA)

Stream RTSP camera feeds to Prusa Connect using the **Prusa Camera Service v1 API** from a Home Assistant add-on. Fork of [schmacka/Prusa-Connect-RTSP-HA](https://github.com/schmacka/Prusa-Connect-RTSP-HA).

## Important fork notes

- **v1.4.0** updates camera registration and JPEG uploads to the current Camera Service v1 API.
- Install this repository URL in Home Assistant Add-on Store. This fork **builds locally** instead of pulling the original owner's prebuilt container images.
- Supported `upload_interval`: **10, 30, 60, 600** seconds; max JPEG size 1 MB.
- **New camera/token:** start the add-on within 15 minutes; keep the saved fingerprint stable.
- This is an unverified community fork until tested against a real Prusa Connect camera.
- Source: [Prusa Camera Service documentation](https://camera-service.prusa3d.com/docs/).

## Features

- **Multi-camera support**: Configure multiple cameras, each with its own Prusa Connect credentials
- **Password-protected tokens**: Prusa Connect tokens are hidden in the UI
- **Timelapse support**: Optional frame capture for timelapse video generation
- **Upstream drift tracking**: a GitHub Actions workflow reports when upstream
  Prusa-Connect-RTSP changes, for review and hand-merging — it never overwrites
  the add-on's source (see [`upstream/`](upstream/README.md))

## Installation

1. Add this repository to your Home Assistant Add-on Store:
   - Navigate to **Settings** > **Add-ons** > **Add-on Store**
   - Click the menu (three dots) in the top right corner
   - Select **Repositories**
   - Add: `https://github.com/loewi1979/Prusa-Connect-RTSP-HA`

2. Find "Prusa Connect RTSP Camera" in the add-on store and click **Install**

3. Configure your cameras in the **Configuration** tab

4. Start the add-on

## Quick Start

1. Create a new third-party camera in [connect.prusa3d.com](https://connect.prusa3d.com), then copy its token. The fingerprint is generated and stored automatically by this add-on; activate the token within 15 minutes.
2. Configure your RTSP camera URL
3. Start the add-on and check the logs

See [DOCS.md](DOCS.md) for detailed setup instructions.

## Configuration

```yaml
cameras:
  - name: "My Printer"
    rtsp_url: "rtsp://192.168.1.100:554/stream"
    token: "your-prusa-connect-token"
    upload_interval: "10s"
    timelapse_enabled: false
```

### Snapshot upload interval and API rate limit

The [Prusa Camera Service snapshot documentation](https://camera-service.prusa3d.com/docs/guide/snapshots) specifies a maximum of **6 snapshot uploads per minute per camera**. Use an interval of at least **10 seconds**.

The add-on supports the following intervals, matching the API trigger schemes:

| Upload interval (seconds) | Trigger scheme |
| --- | --- |
| 10 (default) | TEN_SEC |
| 30 | THIRTY_SEC |
| 60 | SIXTY_SEC |
| 600 | TEN_MIN |

Home Assistant offers a dropdown with the four supported intervals (10s, 30s, 60s or 600s). The add-on also validates the interval at startup. In YAML, use quoted values such as `upload_interval: "10s"`. If omitted, the interval defaults to 10 seconds. Actual updates may take longer due to capture, processing, network latency or retry backoff. Only the latest snapshot is retained by Prusa.

### RTSP example: Reolink Home Hub Mini with Argus MagiCam

Tested with a Reolink Argus MagiCam connected to channel 3 of a Reolink Home Hub Mini and powered via USB-C.

```text
rtsp://USER:PASS@IP:554/h264Preview_03_main
```

- `USER` and `PASS`: RTSP login credentials for the Home Hub Mini.
- `IP`: IP address of the Home Hub Mini, not the camera.
- `03`: camera channel 3.
- `main`: main stream; use `h264Preview_03_sub` for the lower-resolution substream if available.

Enable RTSP on the hub and replace the placeholders with your own connection details. Test the URL in VLC before configuring the add-on.

## Troubleshooting

### Images fail to upload

Inspect add-on logs for a camera-info registration HTTP status and the snapshot HTTP status. HTTP 403 usually means a token/fingerprint mismatch or an expired 15-minute binding window. This fork uses the current API endpoints and is not dependent on the old webcam.connect.prusa3d.com endpoint.


### HTTP 403: Invalid camera token or fingerprint

Verify the camera token and original fingerprint. If the original fingerprint cannot be recovered or the token has expired, create a new camera/token in Prusa Connect, replace the token in the add-on configuration, clear the optional fingerprint field, save the configuration and restart the add-on within 15 minutes of token creation. A new token generates a new fingerprint automatically. Do not delete the existing Prusa Connect camera until the replacement works.

This can occur after reinstalling the add-on if its stored fingerprint was lost. If the original fingerprint is still available, restore it instead of creating a new token. Never share tokens or fingerprints in public logs or issue reports.

### Camera images don't appear in Prusa Connect while the printer is off

This is expected. Prusa Connect only accepts and displays webcam snapshots while
the associated printer is **online**. The add-on keeps capturing and uploading
frames regardless, but Prusa's server rejects them until the printer reconnects —
so the snapshot simply stops updating in Connect until the printer is back on.

To avoid flooding the log and hammering Prusa's endpoint during this time, the
add-on automatically backs off: after several consecutive rejected uploads it
progressively increases the interval between attempts (up to 5 minutes), logs a
single "backing off" message, and returns to the normal `upload_interval` with an
"uploads resumed" message as soon as the printer comes back online. No action is
needed — images resume on their own.

## Credits

This add-on wraps [Prusa-Connect-RTSP](https://github.com/Knopersikcuo/Prusa-Connect-RTSP) by Knopersikcuo.

## License

This project is provided as-is. See the upstream project for license details.

Version 1.4.1 adds token-based camera identity and optional camera metadata. See add-on documentation for migration precautions and experimental camera types.

## Rotation and camera defaults (1.4.2+)

New configurations default to LINK, LOCAL rotation, 0 degrees, 10-second uploads, timelapse disabled, 30-second frame interval and 24 FPS. LINK avoids the misleading WEB control warning in a tested installation; it does not implement remote control. Existing explicit camera types are retained. LOCAL rotates pixels before MQTT, timelapse and upload, and sends rotation 0 to Prusa. PRUSA sends the configured angle as metadata without rotating pixels; Prusa may ignore it. Missing rotation_mode defaults to LOCAL. See the Reolink RTSP example above. Home Assistant controls the visual list editor; additional entries may not visibly prefill defaults, but omitted optional settings use the defaults at runtime.

If changes to individual cameras in the visual editor are lost, try a private browser window. If that works, clear Home Assistant site data in the normal browser and sign in again. This removes local browser settings, not server configuration. YAML editing is an alternative.

**Upgrade to 1.4.3:** If Home Assistant rejects a previous numeric upload interval, select the new dropdown value or edit YAML to use `upload_interval: "10s"` (or `"30s"`, `"60s"`, `"600s"`). Runtime parsing still accepts legacy numeric values.

### Optional local printer status monitoring

Set `prusalink_url` to the printer base URL (e.g. `http://192.168.1.50`). The add-on polls `/api/v1/status` every `printer_status_check_interval` seconds (default 10). Use `prusalink_username` and `prusalink_password` for HTTP Digest authentication, or `prusalink_api_key` for X-Api-Key authentication (takes precedence). All fields are optional.

With local monitoring configured, PRINTING uses the normal upload interval. All other states, including UNKNOWN, use `ready_upload_interval` (default 300 seconds, allowed range 60–3600 seconds, never shorter than the normal interval). Every observed local status transition schedules a fresh snapshot at the next permitted time (minimum 10 seconds after the last attempt and subject to cloud backoff). Rapid transitions coalesce into one latest snapshot. After success, the regular interval for the current state applies. Without local monitoring, the normal interval remains unchanged. MQTT and timelapse retain separate capture deadlines. Cloud upload failures still trigger exponential backoff.

**Upgrade note (1.4.9):** If Home Assistant previously saved `ready_upload_interval: 10`, change it to `300` in the existing configuration. The schema now requires 60–3600 seconds; runtime falls back to 300 for legacy values below 60. No camera recreation is needed.

### Back up your camera fingerprint

Enable `show_fingerprint_in_log: true` for the camera and restart the add-on to display its fingerprint once at startup. Save the original token and fingerprint securely (for example in a password manager), then disable the option again. After reinstalling, configure the original token and set the optional `fingerprint` field to the saved value. Old add-on logs may not survive uninstalling. Do not share logs containing fingerprints or credentials. This option does not enable token or password logging.
