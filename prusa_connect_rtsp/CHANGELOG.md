# Changelog

## [1.5.0] - 2026-12-20

- Add independent non-printing MQTT image interval (default 300s), using local PrusaLink status when configured; without monitoring, use the normal MQTT interval.

- Add optional per-camera MQTT enable/disable and independent image interval (1–3600 seconds).
- Preserve MQTT enabled and normal upload interval for existing configurations without the new fields; new template suggests 30 seconds.
- Disable MQTT when not needed to avoid unnecessary RTSP captures and local processing outside printing.

## [1.4.9] - 2026-12-20

- Add optional per-camera fingerprint logging at startup, disabled by default.

- Schedule a fresh snapshot on every observed local status transition, including UNKNOWN and recovery, subject to the 10s minimum and cloud retry deadline. Rapid transitions coalesce into the latest snapshot.

- Set initial non-printing interval to 300s and status polling to 10s.
- Require a non-printing interval of at least 60s; legacy values below 60s fall back to 300s at runtime. Existing invalid values may need manual correction in Home Assistant.

## [1.4.8] - 2026-12-20

- With local monitoring enabled, use normal uploads only while PRINTING; slow down all other states including UNKNOWN.
- Upload one final snapshot on FINISHED, then use the slow interval. Preserve cloud retry deadlines and behavior without local monitoring.

## [1.4.7] - 2026-12-20

- Log effective cloud upload interval alongside printer status and configured intervals at startup.
- Recheck upload deadline after frame capture; normalize local status and fix timelapse frame numbering.

## [1.4.6] - 2026-12-20

- Optional local PrusaLink status polling with Digest or API key authentication.
- Slow cloud uploads in READY/IDLE, independent MQTT and timelapse scheduling.
- Preserve normal interval when local status is unavailable; fix backoff cap.
- Stop logging camera fingerprints.

## [1.4.5] - 2026-12-20

- Add actionable HTTP 403 token/fingerprint recovery instructions to registration and snapshot logs, README and documentation.

## [1.4.4] - 2026-12-20

- Restore the initial camera configuration template and bump the version to refresh Supervisor metadata. No runtime behavior changes.

## [1.4.3] - 2026-12-20

- Use text-valued upload interval dropdown (10s, 30s, 60s, 600s); retain legacy numeric parsing at runtime. Existing YAML options may need to be updated to the new selection values.

## [1.4.2] - 2026-12-20

- Restrict upload interval selection to the four supported API trigger schemes via a dropdown.

- Add LOCAL (default) and PRUSA rotation modes; local rotation affects snapshots, MQTT and timelapse.
- Default camera type LINK; existing explicit camera types remain unchanged.
- Add RTSP example and defaults for optional upload and timelapse settings.
- Document browser site-data workaround for visual editor issues.

## [1.4.1] - 2026-12-20

- Persist fingerprints by token hash instead of camera name; migrate matching legacy files.
- Add camera type selector, manufacturer, model and physical rotation metadata.
- Report detected RTSP source resolution during registration.
- Camera type selection is experimental and does not implement remote camera control.


## [1.4.0] - 2026-12-20

### Changed
- Migrated uploads to Prusa Camera Service v1, including camera-info registration and required User-Agent.
- Camera snapshots are automatically compressed/resized to stay below the 1 MB API limit.
- Upload intervals: 10, 30, 60 or 600 seconds (API trigger schemes); default 10 seconds.
- Kept persistent fingerprints, RTSP frame capture, MQTT camera discovery and timelapse.
- Fork builds locally on Home Assistant so installation does not depend on upstream's GHCR packages.

### Notes
- New camera tokens must be activated within 15 minutes; the fingerprint stays bound to its token.
- The API does not expose a generic RTSP gateway camera type, so this bridge uses WEB.


## [1.3.7] - 2026-08-30

### Fixed

- Add-on log no longer prints credentials embedded in the RTSP URL. Any `user:pass@` part is masked as `***:***@`; host, port and path stay visible so connection problems remain diagnosable.

## [1.3.6] - 2026-08-30

### Fixed

- RTSP capture now forces OpenCV's FFMPEG backend (`cv2.CAP_FFMPEG`). The image ships no GStreamer `rtspsrc` plugin, so OpenCV's fallback to GStreamer could never open an RTSP stream and only buried the real error under `missing a required plugin: Real Time Streaming Protocol (RTSP) source` warnings. Unlike the reverted 1.3.3 attempt, this does **not** force RTSP-over-TCP transport, so UDP-only cameras keep working. Thanks @dwaq.

## [1.3.5] - 2026-07-09

### Changed

- Supervisor now pulls prebuilt per-architecture images from GHCR instead of building the add-on locally on each device (added `image:` key). Installs are faster and no longer ship a build toolchain to every device.
- CI now tags pushed images with the add-on version (e.g. `1.3.5`) so the Supervisor can resolve the correct image, alongside the existing `latest`/commit tags.

## [1.3.4] - 2026-07-06

### Fixed

- Reverted the forced FFMPEG/RTSP-over-TCP backend from 1.3.3, which broke camera capture. OpenCV again selects its default backend.

## [1.3.3] - 2026-07-06

### Fixed

- Add-on no longer exits when the camera is briefly unreachable at startup (e.g. on Home Assistant boot). The initial connection test now retries with a delay (configurable via `CONNECT_RETRIES` / `CONNECT_RETRY_DELAY`) instead of quitting on the first failure, removing the need to manually restart.

### Known issues

- Forcing OpenCV's FFMPEG backend (also in this release) broke camera capture for some setups; fixed in 1.3.4.

## [1.3.2] - 2026-07-01

### Fixed

- Install failure on add-on build: `paho-mqtt` now installs from the Alpine `py3-paho-mqtt` package instead of pip (`--break-system-packages`)

### Changed

- `BUILD_FROM` is arch-neutral again (removed hardcoded amd64 default); added `build.yaml` so the Supervisor selects the correct per-architecture base image

## [1.3.1] - 2026-02-26

### Added

- MQTT camera discovery: cameras now appear as Home Assistant camera entities
- Auto-detect MQTT broker from Home Assistant services
- DOCS.md in addon directory for proper documentation link in HA UI

### Fixed

- Timelapse frames no longer wiped on addon restart; cleanup only after successful video creation
- "Weitere Informationen" link now points to addon documentation instead of GitHub

### Changed

- Removed `homeassistant_api` for improved security rating

## [1.2.0] - 2025-12-08

### Added

- Detailed logging showing camera configuration on startup
- Python output prefixed with camera name for multi-camera setups
- Visual separators in logs for easier reading

## [1.1.0] - 2025-12-08

### Added

- Auto-generate camera fingerprints (no manual setup required)
- Fingerprints persist in `/data/fingerprints/` across restarts

### Changed

- Fingerprint field is now optional in configuration
- Simplified documentation and setup process

## [1.0.0] - 2025-12-08

### Added

- Initial release
- Multi-camera support with array-based configuration
- Password-protected token fields in Home Assistant UI
- Timelapse frame capture and video generation
- GitHub Actions workflow for automated upstream sync
- Full documentation and translations
