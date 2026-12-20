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

The changelog lives with the add-on, at
[`prusa_connect_rtsp/CHANGELOG.md`](prusa_connect_rtsp/CHANGELOG.md).

That is the file the Home Assistant Supervisor renders in the add-on's
"Changelog" tab, so it is the single source of truth. This file used to carry a
second, hand-maintained copy that drifted out of date (it stopped at 1.3.2 while
the add-on shipped 1.3.5); it is now a pointer so the two cannot diverge again.
