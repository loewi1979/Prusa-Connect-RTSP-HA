# Prusa Connect RTSP Camera

Stream RTSP camera feeds to Prusa Connect for 3D printer monitoring through Home Assistant.

## Prerequisites

Before setting up this add-on, you'll need:

1. **Prusa Connect Account** - Sign up at [connect.prusa3d.com](https://connect.prusa3d.com)
2. **RTSP Camera** - A camera that supports RTSP streaming
3. **Prusa Connect Token** - See instructions below

## Getting Your Token

1. Log in to [Prusa Connect](https://connect.prusa3d.com)
2. Go to your printer's settings
3. Navigate to the "Camera" section
4. Click "Add new other camera"
5. Copy the generated **Token**

That's it! The fingerprint is automatically generated and persisted by this add-on. **Start the add-on within 15 minutes of creating the camera token.** The token is bound to the initial fingerprint. After switching from the original add-on, create a fresh camera/token if the new add-on has a different fingerprint.

## Current Prusa Camera Service API

This fork uses the current `https://camera-service.prusa3d.com/v1` endpoints:
`PUT /camera-info` at startup, then `PUT /snapshot` for JPEG frames.
Camera registration errors are logged separately from snapshot errors.
The API has no general RTSP camera type: this software gateway identifies as
`LINK`. JPEG snapshots are kept below 1 MB.

## Configuration

### Single Camera Setup

```yaml
cameras:
  - name: "My Printer"
    rtsp_url: "rtsp://192.168.1.100:554/stream"
    token: "your-prusa-connect-token"
    upload_interval: "10s"
    mqtt_enabled: true
    mqtt_upload_interval: 30
    mqtt_ready_upload_interval: 300
    timelapse_enabled: false
```

### Multi-Camera Setup

```yaml
cameras:
  - name: "Printer 1 - MK4"
    rtsp_url: "rtsp://user:pass@192.168.1.100:554/ch0"
    token: "token-for-printer-1"
    upload_interval: "10s"
    timelapse_enabled: true
    timelapse_save_interval: 30
    timelapse_fps: 24
  - name: "Printer 2 - Mini"
    rtsp_url: "rtsp://192.168.1.101:554/stream"
    token: "token-for-printer-2"
    upload_interval: "10s"
    timelapse_enabled: false
```

## Configuration Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `name` | string | required | Friendly name for the camera |
| `rtsp_url` | url | required | RTSP stream URL |
| `token` | password | required | Prusa Connect camera token |
| `fingerprint` | string | auto | Auto-generated. Only set to override. |
| `upload_interval` | selection | 10 | Supported API trigger intervals: 10, 30, 60 or 600 seconds |
| `mqtt_enabled` | bool | true | Enable Home Assistant MQTT camera |
| `mqtt_upload_interval` | int | normal upload interval | Independent local image interval (1–3600 seconds; new template 30) |
| `mqtt_ready_upload_interval` | int | 300 | Local MQTT interval outside PRINTING when PrusaLink monitoring is enabled |
| `timelapse_enabled` | bool | false | Enable timelapse capture |
| `timelapse_save_interval` | int | 30 | Seconds between timelapse frames |
| `timelapse_fps` | int | 24 | FPS for timelapse videos |

### Optional MQTT camera (1.5.0+)

MQTT is only needed for the Home Assistant camera entity, not for Prusa Connect, PrusaLink or timelapse. Set `mqtt_enabled: false` per camera to disable MQTT connections, discovery and image publishing. If a previously discovered entity remains in Home Assistant, remove it manually if desired; retained discovery is not cleared automatically. With MQTT enabled, `mqtt_upload_interval` controls local image updates independently of cloud uploads (1–3600 seconds). With local PrusaLink monitoring configured, PRINTING uses this normal MQTT interval; all other states including UNKNOWN use `mqtt_ready_upload_interval` (default 300 seconds, range 1–3600, never shorter than the normal MQTT interval). Without local monitoring, MQTT always uses its normal interval. Status changes trigger extra cloud snapshots, not extra MQTT publications. New configurations suggest 30 seconds; existing configurations without the field retain their normal cloud interval. MQTT remains enabled by default for backward compatibility. Disable MQTT and timelapse if you only need Prusa Connect and want to avoid unnecessary RTSP captures while idle.

## RTSP URL Examples

Different cameras use different RTSP URL formats:

```
# Generic format
rtsp://IP:PORT/STREAM

# With authentication
rtsp://username:password@IP:PORT/STREAM

# Common examples
rtsp://192.168.1.100:554/stream
rtsp://admin:password@192.168.1.100:554/ch0
rtsp://user:pass@192.168.1.100:554/h264
```

### Common Camera Brands

- **Wyze**: `rtsp://user:pass@IP/live`
- **Reolink**: `rtsp://admin:pass@IP:554/h264Preview_01_main`
- **Hikvision**: `rtsp://admin:pass@IP:554/Streaming/Channels/101`
- **Tapo**: `rtsp://user:pass@IP:554/stream1`
- **Thingino**: `rtsp://thingino:thingino@IP:554/ch0`

## Timelapse Files

When timelapse is enabled, frames are saved to:

```
/share/prusa_connect_rtsp/<camera_name>/
```

Timelapse videos are generated when the add-on stops or restarts.

## Troubleshooting

### Camera won't connect

- Verify RTSP URL is correct using VLC or similar player
- Check that the camera is on the same network as Home Assistant
- Ensure firewall rules allow RTSP traffic (typically port 554)

### 401 Unauthorized errors

- Verify your Prusa Connect token is correct
- If using a custom fingerprint, ensure it matches

### 429 Rate limit errors

- Increase `upload_interval` to reduce request frequency
- Prusa Camera Service allows up to six uploads per minute. Select 10, 30, 60 or 600 seconds.

### High CPU usage

- Reduce resolution at the camera level if possible
- Increase `upload_interval` to reduce processing frequency

## Support

- [GitHub Issues](https://github.com/schmacka/Prusa-Connect-RTSP-HA/issues)
- [Upstream Project](https://github.com/Knopersikcuo/Prusa-Connect-RTSP)

## Camera identity and metadata (1.4.1)

Before upgrading, restore the last working camera name or set its original fingerprint explicitly. Legacy files are named by camera name; if already renamed, the old token association cannot be inferred safely. After one successful migration, renaming does not change the fingerprint. A new token normally receives a new identity. An explicit fingerprint overrides the stored value.

Optional settings: `camera_type` (LINK default, ESP32, Buddy3D, LINK, INTERNAL), `manufacturer`, `model`, and `rotation` (quoted 0, 90, 180, 270). See rotation modes below. Source resolution is detected at startup; compressed snapshots may be smaller. Camera type changes classification only, not remote control capability. MQTT entity names still depend on the camera name.

## Rotation and camera defaults (1.4.2+)

New configurations default to LINK, LOCAL rotation, 0 degrees, 10-second uploads, timelapse disabled, 30-second frame interval and 24 FPS. LINK avoids the misleading WEB control warning in a tested installation; it does not implement remote control. Existing explicit camera types are retained. LOCAL rotates pixels before MQTT, timelapse and upload, and sends rotation 0 to Prusa. PRUSA sends the configured angle as metadata without rotating pixels; Prusa may ignore it. Missing rotation_mode defaults to LOCAL. Example RTSP URL: `rtsp://USER:PASS@IP:554/h264Preview_03_main` (replace placeholders). Home Assistant controls the visual list editor; additional entries may not visibly prefill defaults, but omitted optional settings use the defaults at runtime.

If changes to individual cameras in the visual editor are lost, try a private browser window. If that works, clear Home Assistant site data in the normal browser and sign in again. This removes local browser settings, not server configuration. YAML editing is an alternative.

**Upgrade to 1.4.3:** If Home Assistant rejects a previous numeric upload interval, select the new dropdown value or edit YAML to use `upload_interval: "10s"` (or `"30s"`, `"60s"`, `"600s"`). Runtime parsing still accepts legacy numeric values.


### HTTP 403: Invalid camera token or fingerprint

Verify the camera token and original fingerprint. If the original fingerprint cannot be recovered or the token has expired, create a new camera/token in Prusa Connect, replace the token in the add-on configuration, clear the optional fingerprint field, save the configuration and restart the add-on within 15 minutes of token creation. A new token generates a new fingerprint automatically. Do not delete the existing Prusa Connect camera until the replacement works.

This can occur after reinstalling the add-on if its stored fingerprint was lost. If the original fingerprint is still available, restore it instead of creating a new token. Never share tokens or fingerprints in public logs or issue reports.

### Optional local printer status monitoring

Set `prusalink_url` to the printer base URL (e.g. `http://192.168.1.50`). The add-on polls `/api/v1/status` every `printer_status_check_interval` seconds (default 10). Use `prusalink_username` and `prusalink_password` for HTTP Digest authentication, or `prusalink_api_key` for X-Api-Key authentication (takes precedence). All fields are optional.

With local monitoring configured, PRINTING uses the normal upload interval. All other states, including UNKNOWN, use `ready_upload_interval` (default 300 seconds, allowed range 60–3600 seconds, never shorter than the normal interval). Every observed local status transition schedules a fresh snapshot at the next permitted time (minimum 10 seconds after the last attempt and subject to cloud backoff). Rapid transitions coalesce into one latest snapshot. After success, the regular interval for the current state applies. Without local monitoring, the normal interval remains unchanged. MQTT and timelapse retain separate capture deadlines. Cloud upload failures still trigger exponential backoff.

**Upgrade note (1.4.9):** If Home Assistant previously saved `ready_upload_interval: 10`, change it to `300` in the existing configuration. The schema now requires 60–3600 seconds; runtime falls back to 300 for legacy values below 60. No camera recreation is needed.

### Back up your camera fingerprint

Enable `show_fingerprint_in_log: true` for the camera and restart the add-on to display its fingerprint once at startup. Save the original token and fingerprint securely (for example in a password manager), then disable the option again. After reinstalling, configure the original token and set the optional `fingerprint` field to the saved value. Old add-on logs may not survive uninstalling. Do not share logs containing fingerprints or credentials. This option does not enable token or password logging.
