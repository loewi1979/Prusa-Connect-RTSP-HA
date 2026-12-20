# Home Assistant Add-on: Prusa Connect RTSP Camera

[![Open your Home Assistant instance and show the add add-on repository dialog](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Floewi1979%2FPrusa-Connect-RTSP-HA)

Stream RTSP camera feeds to Prusa Connect using the **Prusa Camera Service v1 API** from a Home Assistant add-on. Fork of [schmacka/Prusa-Connect-RTSP-HA](https://github.com/schmacka/Prusa-Connect-RTSP-HA).

## Important fork notes

Current documented version: **1.5.0**.

- **v1.4.0** updates camera registration and JPEG uploads to the current Camera Service v1 API.
- Install this repository URL in Home Assistant Add-on Store. This fork **builds locally** instead of pulling the original owner's prebuilt container images.
- Supported `upload_interval`: **10s, 30s, 60s, 600s**; max JPEG size 1 MB.
- **New camera/token:** start the add-on within 15 minutes; keep the saved fingerprint stable.
- Community fork, tested by the maintainer with an Original Prusa MK4S and Reolink Argus MagiCam via Home Hub Mini. Other printer/camera combinations are not necessarily verified.
- Source: [Prusa Camera Service documentation](https://camera-service.prusa3d.com/docs/).

## Features

- **Multi-camera support**: Configure multiple cameras, each with its own Prusa Connect credentials
- **Password-protected tokens**: Prusa Connect tokens are hidden in the UI
- **Stable camera identity**: Token-based fingerprint storage and optional startup logging for recovery
- **Camera metadata and rotation**: Configurable camera type, manufacturer, model and local or Prusa-side rotation
- **Adaptive uploads**: Optional local PrusaLink status monitoring and snapshots on status changes
- **Home Assistant MQTT camera**: Optional per-camera discovery and independent image interval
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
    camera_type: LINK
    manufacturer: ""
    model: ""
    rotation_mode: LOCAL
    rotation: "0"
    show_fingerprint_in_log: false
    printer_status_check_interval: 10
    ready_upload_interval: 300
    mqtt_enabled: true
    mqtt_upload_interval: 30
    mqtt_ready_upload_interval: 300
    timelapse_enabled: false
    timelapse_save_interval: 30
    timelapse_fps: 24
    # fingerprint: "saved-fingerprint"  # optional recovery override
    # prusalink_url: "http://192.168.1.50"
    # prusalink_username: "maker"
    # prusalink_password: "your-password"
    # prusalink_api_key: "your-api-key"  # alternative; takes precedence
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

### Rotation and camera defaults (1.4.2+)

New configurations default to LINK, LOCAL rotation, 0 degrees, 10-second uploads, timelapse disabled, 30-second frame interval and 24 FPS. LINK avoids the misleading WEB control warning in a tested installation; it does not implement remote control. Existing explicit camera types are retained. LOCAL rotates pixels before MQTT, timelapse and upload, and sends rotation 0 to Prusa. PRUSA sends the configured angle as metadata without rotating pixels; Prusa may ignore it. Missing rotation_mode defaults to LOCAL. See the Reolink RTSP example above. Home Assistant controls the visual list editor; additional entries may not visibly prefill defaults, but omitted optional settings use the defaults at runtime.

### Optional MQTT camera (1.5.0+)

MQTT is only needed for the Home Assistant camera entity, not for Prusa Connect, PrusaLink or timelapse. Set `mqtt_enabled: false` per camera to disable MQTT connections, discovery and image publishing. If a previously discovered entity remains in Home Assistant, remove it manually if desired; retained discovery is not cleared automatically. With MQTT enabled, `mqtt_upload_interval` controls local image updates independently of cloud uploads (1–3600 seconds). With local PrusaLink monitoring configured, PRINTING uses this normal MQTT interval; all other states including UNKNOWN use `mqtt_ready_upload_interval` (default 300 seconds, range 1–3600, never shorter than the normal MQTT interval). Without local monitoring, MQTT always uses its normal interval. Status changes trigger extra cloud snapshots, not extra MQTT publications. New configurations suggest 30 seconds; existing configurations without the field retain their normal cloud interval. MQTT remains enabled by default for backward compatibility. Disable MQTT and timelapse if you only need Prusa Connect and want to avoid unnecessary RTSP captures while idle.

When MQTT is enabled and a broker and the Home Assistant MQTT integration are available, MQTT Discovery automatically creates a camera entity in Home Assistant. This entity displays the latest JPEG snapshot at the configured MQTT interval, not a live video stream. Find the entity under **Settings > Devices & services > MQTT** and add it to a dashboard using a Picture Entity card, for example:

```yaml
type: picture-entity
entity: camera.prusa_mk4s
name: Prusa MK4S
show_name: true
show_state: false
camera_view: auto
```

Replace `camera.prusa_mk4s` with your actual camera entity ID. Local image rotation also applies to MQTT snapshots.

### Optional local printer status monitoring

Local printer status monitoring is designed to avoid unnecessary snapshot captures and cloud uploads when the printer is not actively printing. By reducing the upload frequency during idle, finished or unavailable states, the add-on reduces unnecessary processing, network traffic and requests to the Prusa Camera Service, while keeping frequent updates during printing and providing a fresh snapshot on status changes. MQTT uses its own status-dependent intervals; timelapse remains independent. Both may still generate local processing and network traffic.

Set `prusalink_url` to the printer base URL (e.g. `http://192.168.1.50`). The add-on polls `/api/v1/status` every `printer_status_check_interval` seconds (default 10). Use `prusalink_username` and `prusalink_password` for HTTP Digest authentication, or `prusalink_api_key` for X-Api-Key authentication (takes precedence). All fields are optional. On the MK4S, look for PrusaLink credentials on the printer display under Settings > Network > PrusaLink; menu wording may vary with firmware. See [Prusa network setup](https://help.prusa3d.com/article/network-connection-core-one-l-core-one-mk4s-mk3-9s_736892).

With local monitoring configured, PRINTING uses the normal upload interval. All other states, including UNKNOWN, use `ready_upload_interval` (default 300 seconds, allowed range 60–3600 seconds, never shorter than the normal interval). Every observed local status transition schedules a fresh snapshot at the next permitted time (minimum 10 seconds after the last attempt and subject to cloud backoff). Rapid transitions coalesce into one latest snapshot. After success, the regular interval for the current state applies. Without local monitoring, the normal interval remains unchanged. MQTT and timelapse retain separate capture deadlines. Cloud upload failures still trigger exponential backoff.

**Upgrade note (1.4.9):** If Home Assistant previously saved `ready_upload_interval: 10`, change it to `300` in the existing configuration. The schema now requires 60–3600 seconds; runtime falls back to 300 for legacy values below 60. No camera recreation is needed.

### Back up your camera fingerprint

Enable `show_fingerprint_in_log: true` for the camera and restart the add-on to display its fingerprint once at startup. Save the original token and fingerprint securely (for example in a password manager), then disable the option again. After reinstalling, configure the original token and set the optional `fingerprint` field to the saved value. Old add-on logs may not survive uninstalling. Do not share logs containing fingerprints or credentials. This option does not enable token or password logging.

## Troubleshooting

### Images fail to upload

Inspect add-on logs for a camera-info registration HTTP status and the snapshot HTTP status. HTTP 403 usually means a token/fingerprint mismatch or an expired 15-minute binding window. This fork uses the current API endpoints and is not dependent on the old webcam.connect.prusa3d.com endpoint.


### HTTP 403: Invalid camera token or fingerprint

Verify the camera token and original fingerprint. If the original fingerprint cannot be recovered or the token has expired, create a new camera/token in Prusa Connect, replace the token in the add-on configuration, clear the optional fingerprint field, save the configuration and restart the add-on within 15 minutes of token creation. A new token generates a new fingerprint automatically. Do not delete the existing Prusa Connect camera until the replacement works.

This can occur after reinstalling the add-on if its stored fingerprint was lost. If the original fingerprint is still available, restore it instead of creating a new token. Never share tokens or fingerprints in public logs or issue reports.

### Printer offline or upload failures

Prusa Connect can continue accepting snapshots even when the associated printer is offline (observed with the MK4S). Local PrusaLink monitoring is therefore recommended to reduce unnecessary cloud uploads. With monitoring enabled, UNKNOWN uses the non-printing interval.

After repeated failed cloud uploads, the add-on increases the retry interval exponentially, normally up to 300 seconds (never below the configured normal interval). Successful uploads clear the backoff. MQTT and timelapse retain separate capture deadlines.

### Configuration changes are not saved in the visual editor

If changes to individual cameras in the visual editor are lost, try a private browser window. If that works, clear Home Assistant site data in the normal browser and sign in again. This removes local browser settings, not server configuration. YAML editing is an alternative.

**Upgrade to 1.4.3:** If Home Assistant rejects a previous numeric upload interval, select the new dropdown value or edit YAML to use `upload_interval: "10s"` (or `"30s"`, `"60s"`, `"600s"`). Runtime parsing still accepts legacy numeric values.

## Credits

This add-on wraps [Prusa-Connect-RTSP](https://github.com/Knopersikcuo/Prusa-Connect-RTSP) by Knopersikcuo.

## License

This project is provided as-is. See the upstream project for license details.

