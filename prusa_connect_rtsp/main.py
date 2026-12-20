import os
import cv2
import requests
import time
import json
from datetime import datetime
import glob
from rotation import Rotation
from printer_status import PrinterMonitor, effective_interval
from prusa_camera_api import PrusaCameraService, MAX_JPEG_BYTES, parse_upload_interval

# Number of times / delay to retry the initial camera connection at startup.
# Cameras and networking are often not ready the instant the add-on boots, so we
# retry instead of exiting immediately (which forced a manual restart).
CONNECT_RETRIES = int(os.environ.get("CONNECT_RETRIES", "12"))
CONNECT_RETRY_DELAY = int(os.environ.get("CONNECT_RETRY_DELAY", "10"))

# Get configuration from ENV or set default values
TOKEN = os.environ.get("TOKEN", "YOUR_TOKEN_HERE")
FINGERPRINT = os.environ.get("FINGERPRINT", "YOUR_FINGERPRINT_HERE")
RTSP_URL = os.environ.get("RTSP_URL")

ROTATION = Rotation(os.environ.get("CAMERA_ROTATION_MODE", "LOCAL"), int(os.environ.get("CAMERA_ROTATION", "0")))

# Upload frequency configuration (in seconds)
try:
    UPLOAD_INTERVAL = parse_upload_interval(os.environ.get("UPLOAD_INTERVAL", "10s"))
except ValueError as exc:
    raise SystemExit(str(exc)) from exc

# Back off on failed cloud uploads, independently of local printer status.
OFFLINE_BACKOFF_THRESHOLD = int(os.environ.get("OFFLINE_BACKOFF_THRESHOLD", "3"))  # consecutive failures before backing off
OFFLINE_BACKOFF_MAX = max(UPLOAD_INTERVAL, int(os.environ.get("OFFLINE_BACKOFF_MAX", "300")))            # max seconds between attempts while backed off

# Timelapse configuration
ENABLE_TIMELAPSE = os.environ.get("ENABLE_TIMELAPSE", "false").lower() == "true"
TIMELAPSE_SAVE_INTERVAL = int(os.environ.get("TIMELAPSE_SAVE_INTERVAL", "30"))  # Save frame every X seconds
TIMELAPSE_DIR = os.environ.get("TIMELAPSE_DIR", "timelapse_frames")
TIMELAPSE_FPS = int(os.environ.get("TIMELAPSE_FPS", "24"))  # FPS for timelapse video

# MQTT configuration (auto-detected from Home Assistant)
MQTT_ENABLED = os.environ.get("MQTT_ENABLED", "true").lower() == "true"
MQTT_UPLOAD_INTERVAL = int(os.environ.get("MQTT_UPLOAD_INTERVAL") or UPLOAD_INTERVAL)
MQTT_READY_UPLOAD_INTERVAL = int(os.environ.get("MQTT_READY_UPLOAD_INTERVAL") or 300)
if not 1 <= MQTT_READY_UPLOAD_INTERVAL <= 3600:
    raise SystemExit("mqtt_ready_upload_interval must be between 1 and 3600 seconds")
if not 1 <= MQTT_UPLOAD_INTERVAL <= 3600:
    raise SystemExit("mqtt_upload_interval must be between 1 and 3600 seconds")
MQTT_HOST = os.environ.get("MQTT_HOST")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_USER = os.environ.get("MQTT_USER")
MQTT_PASS = os.environ.get("MQTT_PASS")
CAMERA_NAME = os.environ.get("CAMERA_NAME", "Printer Camera")
CAMERA_SLUG = os.environ.get("CAMERA_SLUG", "printer_camera").lower().replace(" ", "_")

# MQTT client setup
mqtt_client = None
mqtt_connected = False

if MQTT_ENABLED and MQTT_HOST:
    try:
        import paho.mqtt.client as paho_mqtt

        MQTT_IMAGE_TOPIC = f"prusa_connect_rtsp/{CAMERA_SLUG}/image"
        MQTT_AVAIL_TOPIC = f"prusa_connect_rtsp/{CAMERA_SLUG}/availability"
        MQTT_DISCOVERY_TOPIC = f"homeassistant/camera/prusa_rtsp_{CAMERA_SLUG}/config"

        def on_mqtt_connect(client, userdata, flags, rc):
            global mqtt_connected
            if rc == 0:
                mqtt_connected = True
                print(f"📡 MQTT connected to {MQTT_HOST}:{MQTT_PORT}; image interval {MQTT_UPLOAD_INTERVAL}s")
                # Publish availability
                client.publish(MQTT_AVAIL_TOPIC, "online", retain=True)
                # Publish HA MQTT discovery config
                discovery_payload = json.dumps({
                    "name": CAMERA_NAME,
                    "unique_id": f"prusa_rtsp_{CAMERA_SLUG}",
                    "topic": MQTT_IMAGE_TOPIC,
                    "availability_topic": MQTT_AVAIL_TOPIC,
                    "device": {
                        "identifiers": [f"prusa_connect_rtsp_{CAMERA_SLUG}"],
                        "name": CAMERA_NAME,
                        "manufacturer": "Prusa Connect RTSP",
                    },
                })
                client.publish(MQTT_DISCOVERY_TOPIC, discovery_payload, retain=True)
                print(f"📡 MQTT discovery published for {CAMERA_NAME}")
            else:
                print(f"⚠️ MQTT connection failed with code {rc}")

        def on_mqtt_disconnect(client, userdata, rc):
            global mqtt_connected
            mqtt_connected = False
            if rc != 0:
                print(f"⚠️ MQTT disconnected unexpectedly (rc={rc}), will auto-reconnect")

        mqtt_client = paho_mqtt.Client()
        if MQTT_USER:
            mqtt_client.username_pw_set(MQTT_USER, MQTT_PASS)
        # Set Last Will and Testament
        mqtt_client.will_set(
            f"prusa_connect_rtsp/{CAMERA_SLUG}/availability",
            "offline",
            retain=True,
        )
        mqtt_client.on_connect = on_mqtt_connect
        mqtt_client.on_disconnect = on_mqtt_disconnect
        mqtt_client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=60)
        mqtt_client.loop_start()
    except Exception as e:
        print(f"⚠️ MQTT setup failed: {e} - continuing without MQTT")
        mqtt_client = None
elif not MQTT_ENABLED:
    print("MQTT disabled for this camera")
else:
    print("ℹ️ MQTT not configured - camera entity will not be available in Home Assistant")

# Check if RTSP_URL is set
if not RTSP_URL:
    print("❌ RTSP_URL is not set. Use: set RTSP_URL=rtsp://your-camera-url")
    exit(1)

# Check fingerprint format and convert if needed
if len(FINGERPRINT) == 40:  # SHA1 hex format
    print("Fingerprint configured (hex)")
    # Keep as hex string - this might be the correct format
    fingerprint_header = FINGERPRINT
else:
    print("Fingerprint configured (custom)")
    fingerprint_header = FINGERPRINT

print(f"📊 Upload interval: {UPLOAD_INTERVAL} seconds")
print("🔄 Camera Service v1; fresh HTTP request for each frame")
print("📷 New camera connection for each frame (fresh frames fix)")

prusa_service = PrusaCameraService(TOKEN, fingerprint_header)


def cleanup_timelapse_directory():
    """
    Cleans up the timelapse directory by removing all files
    """
    try:
        if os.path.exists(TIMELAPSE_DIR):
            files = glob.glob(os.path.join(TIMELAPSE_DIR, "*"))
            for file in files:
                os.remove(file)
            print(f"🗑️ Cleared timelapse directory: {TIMELAPSE_DIR}")
        else:
            print(f"⚠️ Timelapse directory does not exist: {TIMELAPSE_DIR}")
    except Exception as e:
        print(f"❌ Error clearing timelapse directory: {e}")

if ENABLE_TIMELAPSE:
    print(f"🎬 Timelapse enabled: saving every {TIMELAPSE_SAVE_INTERVAL}s, FPS: {TIMELAPSE_FPS}")
    # Create timelapse frames folder
    if not os.path.exists(TIMELAPSE_DIR):
        os.makedirs(TIMELAPSE_DIR)
        print(f"📁 Created folder: {TIMELAPSE_DIR}")

    # Count existing frames from previous sessions
    existing_frames = glob.glob(os.path.join(TIMELAPSE_DIR, "*.jpg"))
    if existing_frames:
        print(f"📂 Found {len(existing_frames)} existing timelapse frames from previous sessions")

def capture_frame_from_camera():
    """
    Captures a single frame from RTSP camera, opening and closing connection

    Returns:
        numpy.ndarray or None: Frame or None on error
    """
    cap = None
    try:
        # Open new camera connection, forcing FFMPEG backend to avoid GStreamer
        # missing RTSP plugin errors on Alpine-based containers.
        cap = cv2.VideoCapture(RTSP_URL, cv2.CAP_FFMPEG)
        if not cap.isOpened():
            print("❌ Cannot open RTSP camera")
            return None

        # Set buffer to minimum to get freshest frame
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        # Skip first few frames to get the freshest one
        for _ in range(3):
            ret, frame = cap.read()
            if not ret:
                break

        # Get final frame
        ret, frame = cap.read()
        if ret:
            return ROTATION.apply(frame, cv2)
        else:
            print("❌ Cannot capture frame from camera")
            return None

    except Exception as e:
        print(f"❌ Error capturing frame: {e}")
        return None
    finally:
        # Always close camera connection
        if cap is not None:
            cap.release()

def encode_snapshot(frame):
    """Encode a JPEG within the Camera Service 1,000,000-byte limit."""
    working = frame
    for _ in range(6):
        for quality in (85, 75, 60, 45):
            ok, jpeg = cv2.imencode(
                ".jpg", working, [int(cv2.IMWRITE_JPEG_QUALITY), quality]
            )
            if ok and len(jpeg) <= MAX_JPEG_BYTES:
                return jpeg.tobytes()
        height, width = working.shape[:2]
        if min(height, width) <= 240:
            break
        working = cv2.resize(
            working, (max(1, int(width * 0.8)), max(1, int(height * 0.8)))
        )
    return None


def send_frame_to_prusa(image_bytes):
    """Return (transport_success, status_code, response_text)."""
    try:
        response = prusa_service.upload(image_bytes)
        return True, response.status_code, response.text
    except requests.RequestException as exc:
        return False, 0, str(exc)


def save_timelapse_frame(frame, frame_count):
    """
    Saves frame to file for timelapse

    Args:
        frame: OpenCV frame
        frame_count: Frame number
    """
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"frame_{frame_count:06d}_{timestamp}.jpg"
        filepath = os.path.join(TIMELAPSE_DIR, filename)

        # Resize frame for timelapse (optional)
        height, width = frame.shape[:2]
        if width > 1920:  # Reduce if too large
            new_width = 1920
            new_height = int(height * (new_width / width))
            frame = cv2.resize(frame, (new_width, new_height))

        cv2.imwrite(filepath, frame)
        return True
    except Exception as e:
        print(f"❌ Error saving timelapse frame: {e}")
        return False

def create_timelapse_video():
    """
    Creates timelapse video from saved frames using OpenCV
    """
    try:
        # Find all JPG files in timelapse folder
        image_files = sorted(glob.glob(os.path.join(TIMELAPSE_DIR, "*.jpg")))

        if len(image_files) < 2:
            print(f"⚠️ Not enough frames to create timelapse (found: {len(image_files)})")
            return False

        print(f"🎬 Creating timelapse from {len(image_files)} frames...")

        # Create timestamp for filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f"timelapse_{timestamp}.mp4"

        # Read first frame to check size
        first_frame = cv2.imread(image_files[0])
        if first_frame is None:
            print("❌ Cannot read first frame")
            return False

        height, width, _ = first_frame.shape
        print(f"📏 Frame size: {width}x{height}")

        # Configure VideoWriter
        # Try different codecs
        fourcc_options = [
            cv2.VideoWriter_fourcc(*'mp4v'),  # MP4
            cv2.VideoWriter_fourcc(*'XVID'),  # AVI
            cv2.VideoWriter_fourcc(*'MJPG'),  # Motion JPEG
        ]

        video_writer = None
        for fourcc in fourcc_options:
            try:
                video_writer = cv2.VideoWriter(output_filename, fourcc, TIMELAPSE_FPS, (width, height))
                if video_writer.isOpened():
                    print(f"✅ Codec configured successfully")
                    break
                else:
                    video_writer.release()
                    video_writer = None
            except:
                continue

        if video_writer is None:
            print("❌ Cannot configure VideoWriter")
            return False

        # Write frames to video
        print("🎥 Writing frames to video...")
        for i, image_file in enumerate(image_files):
            frame = cv2.imread(image_file)
            if frame is not None:
                # Ensure frame has correct size
                if frame.shape[:2] != (height, width):
                    frame = cv2.resize(frame, (width, height))
                video_writer.write(frame)

                # Show progress every 10 frames
                if i % 10 == 0:
                    print(f"   📝 Processed {i+1}/{len(image_files)} frames...")

        # Release VideoWriter
        video_writer.release()

        # Check if file was created
        if os.path.exists(output_filename):
            file_size = os.path.getsize(output_filename) / 1024 / 1024  # MB
            duration = len(image_files) / TIMELAPSE_FPS
            print(f"✅ Timelapse created: {output_filename}")
            print(f"📊 Duration: {duration:.1f}s at {TIMELAPSE_FPS} FPS")
            print(f"📊 File size: {file_size:.1f} MB")
            return True
        else:
            print("❌ Video file was not created")
            return False

    except Exception as e:
        print(f"❌ Error creating timelapse: {e}")
        return False

def cleanup_old_frames(max_frames=100000):
    """
    Removes oldest frames if there are too many

    Args:
        max_frames: Maximum number of frames to keep
    """
    try:
        image_files = sorted(glob.glob(os.path.join(TIMELAPSE_DIR, "*.jpg")))

        if len(image_files) > max_frames:
            files_to_remove = image_files[:-max_frames]  # Keep only last max_frames
            for file in files_to_remove:
                os.remove(file)
            print(f"🧹 Removed {len(files_to_remove)} old frames")

    except Exception as e:
        print(f"❌ Error cleaning up frames: {e}")

# Test camera connection, retrying so a not-yet-ready camera/network at boot
# doesn't force the user to manually restart the add-on.
print("🔌 Testing camera connection...")
test_frame = None
for attempt in range(1, CONNECT_RETRIES + 1):
    test_frame = capture_frame_from_camera()
    if test_frame is not None:
        break
    if attempt < CONNECT_RETRIES:
        print(f"⏳ Camera not reachable yet (attempt {attempt}/{CONNECT_RETRIES}). "
              f"Retrying in {CONNECT_RETRY_DELAY}s...")
        time.sleep(CONNECT_RETRY_DELAY)

if test_frame is None:
    print(f"❌ Cannot connect to RTSP camera after {CONNECT_RETRIES} attempts.")
    exit(1)

height, width = test_frame.shape[:2]
try:
    registration = prusa_service.register(
        CAMERA_NAME, UPLOAD_INTERVAL,
        camera_type=os.environ.get("CAMERA_TYPE", "LINK"),
        manufacturer=os.environ.get("CAMERA_MANUFACTURER") or "Community",
        model=os.environ.get("CAMERA_MODEL") or "Home Assistant RTSP bridge",
        rotation=ROTATION.prusa_angle,
        resolution=(width, height),
    )
    if registration.status_code != 200:
        print(f"❌ Camera registration failed: HTTP {registration.status_code} - {registration.text[:500]}")
        if registration.status_code == 403:
            print("💡 Verify the camera token and original fingerprint. If the original fingerprint cannot be recovered or the token has expired, create a new camera/token in Prusa Connect, replace the token in the add-on configuration, clear the optional fingerprint field, save the configuration and restart the add-on within 15 minutes of token creation. A new token generates a new fingerprint automatically. Do not delete the existing Prusa Connect camera until the replacement works.")
        raise SystemExit(1)
    print(f"✅ Camera registered with Prusa Camera Service v1 ({width}x{height})")
except (requests.RequestException, ValueError) as exc:
    print(f"❌ Camera registration failed: {exc}")
    raise SystemExit(1)

print("✅ Camera connection working. Starting frame upload...")

frame_count = 0
successful_uploads = 0
last_timelapse_save = 0
consecutive_failures = 0
backoff_active = False
monitor = PrinterMonitor(
    os.environ.get("PRUSALINK_URL", ""),
    os.environ.get("PRUSALINK_USERNAME", ""),
    os.environ.get("PRUSALINK_PASSWORD", ""),
    os.environ.get("PRUSALINK_API_KEY", ""),
    int(os.environ.get("PRINTER_STATUS_CHECK_INTERVAL", "10")),
)
ready_interval = int(os.environ.get("READY_UPLOAD_INTERVAL", "300"))
if ready_interval < 60:
    print("Non-printing interval below 60s; using default 300s. Update the add-on configuration.")
    ready_interval = 300
print(f"Upload configuration: normal={UPLOAD_INTERVAL}s, non-printing={max(UPLOAD_INTERVAL, ready_interval)}s")
last_upload = float("-inf")
retry_at = 0
last_capture = float("-inf")
capture_count = 0
last_mqtt = float("-inf")
last_timelapse_save = float("-inf")
monitor.start()
previous_status = None
previous_state = None
status_snapshot_pending = False
monitoring_enabled = bool(monitor.args[0])

try:
    while True:
        now = time.monotonic()
        state, reason = monitor.status
        if state != previous_state:
            if monitoring_enabled and previous_state is not None:
                status_snapshot_pending = True
                print(f"Status changed: {previous_state} -> {state} => Scheduling snapshot")
            previous_state = state
        interval = effective_interval(state, UPLOAD_INTERVAL, ready_interval, monitoring_enabled)
        mqtt_interval = effective_interval(state, MQTT_UPLOAD_INTERVAL, MQTT_READY_UPLOAD_INTERVAL, monitoring_enabled)
        if (state, reason, interval, mqtt_interval) != previous_status:
            detail = f" ({reason})" if reason else ""
            print(f"Printer Status: {state}{detail} => Setting Upload Interval to {interval} sec")
            if MQTT_ENABLED:
                print(f"MQTT image interval: {mqtt_interval}s")
            previous_status = (state, reason, interval, mqtt_interval)
        upload_due = now >= max(last_upload + (10 if status_snapshot_pending else interval), retry_at)
        mqtt_due = bool(mqtt_client and mqtt_connected and now >= last_mqtt + mqtt_interval)
        timelapse_due = ENABLE_TIMELAPSE and now >= last_timelapse_save + TIMELAPSE_SAVE_INTERVAL
        if not (upload_due or mqtt_due or timelapse_due):
            time.sleep(0.5)
            continue
        if now < last_capture + 1:
            time.sleep(0.5)
            continue
        last_capture = now
        # Capture fresh frame from camera (new connection)
        frame = capture_frame_from_camera()
        if frame is None:
            print("⚠️ Frame capture error. Waiting...")
            time.sleep(5)
            continue

        current_time = time.monotonic()
        capture_count += 1

        # Save frame to timelapse if enabled
        if ENABLE_TIMELAPSE and (current_time - last_timelapse_save) >= TIMELAPSE_SAVE_INTERVAL:
            if save_timelapse_frame(frame, capture_count):
                last_timelapse_save = current_time

                # Clean up old frames occasionally
                if capture_count % 100 == 0:
                    cleanup_old_frames()

        if not (upload_due or mqtt_due):
            continue

        # Encode a snapshot within the API's strict 1 MB maximum.
        image_bytes = encode_snapshot(frame)
        if image_bytes is None:
            print("⚠️ Could not encode a JPEG within the 1 MB limit")
            time.sleep(UPLOAD_INTERVAL)
            continue

        # Publish frame to MQTT for Home Assistant camera entity
        if mqtt_due:
            try:
                mqtt_client.publish(MQTT_IMAGE_TOPIC, image_bytes, retain=False)
                last_mqtt = current_time
            except Exception as e:
                print(f"⚠️ MQTT publish failed: {e}")

        # Recheck after capture: the polling thread may have changed state.
        state, reason = monitor.status
        if state != previous_state:
            if monitoring_enabled and previous_state is not None:
                status_snapshot_pending = True
                print(f"Status changed: {previous_state} -> {state} => Scheduling snapshot")
            previous_state = state
        interval = effective_interval(state, UPLOAD_INTERVAL, ready_interval, monitoring_enabled)
        if time.monotonic() < max(last_upload + (10 if status_snapshot_pending else interval), retry_at):
            continue
        last_upload = time.monotonic()
        # Send frame using new HTTP session
        success, status_code, response_text = send_frame_to_prusa(image_bytes)

        frame_count += 1

        if success and status_code == 200:
            successful_uploads += 1
            if status_snapshot_pending:
                status_snapshot_pending = False
                print("Status change snapshot uploaded successfully")
            if backoff_active:
                print("✅ Uploads accepted again — resuming normal interval")
                backoff_active = False
            consecutive_failures = 0
            retry_at = 0
            print(f"📤 Frame #{frame_count} sent successfully. Size: {len(image_bytes)} bytes. Success: {successful_uploads}/{frame_count}")
        else:
            consecutive_failures += 1

            # Only log the detailed error while we're not yet in steady backoff,
            # so a persistently offline printer doesn't flood the log every tick.
            if not backoff_active:
                if success and status_code in (429, 503):
                    print(f"⚠️ API rate limited (HTTP {status_code}); retrying with backoff")
                else:
                    print(f"⚠️ Upload error #{frame_count}: {status_code} - {response_text}")
                    if status_code == 401:
                        print("💡 Check if token and fingerprint are correct")
                    elif status_code == 400:
                        print("💡 Bad request: verify API headers and JPEG data")
                    elif status_code == 403:
                        print("💡 Verify the camera token and original fingerprint. If the original fingerprint cannot be recovered or the token has expired, create a new camera/token in Prusa Connect, replace the token in the add-on configuration, clear the optional fingerprint field, save the configuration and restart the add-on within 15 minutes of token creation. A new token generates a new fingerprint automatically. Do not delete the existing Prusa Connect camera until the replacement works.")
                    elif status_code in (413, 415, 422):
                        print("💡 Image size/type or API request validation error")
                    elif not success:
                        print("💡 Connection error - check internet connection")

            if consecutive_failures >= OFFLINE_BACKOFF_THRESHOLD:
                # Exponential backoff, capped, so we stop hammering Prusa while it
                # keeps rejecting frames (typically because the printer is offline).
                sleep_time = min(
                    UPLOAD_INTERVAL * 2 ** min(30, consecutive_failures - OFFLINE_BACKOFF_THRESHOLD + 1),
                    OFFLINE_BACKOFF_MAX,
                )
                if not backoff_active:
                    backoff_active = True
                    print(f"⏸️ Camera Service rejected repeated uploads. "
                          f"Backing off to up to {OFFLINE_BACKOFF_MAX}s between attempts until it recovers.")
            else:
                sleep_time = UPLOAD_INTERVAL

            retry_at = last_upload + sleep_time

except KeyboardInterrupt:
    print("\n🛑 Stopped by user")

    # Create timelapse on exit if enabled
    if ENABLE_TIMELAPSE:
        print("🎬 Creating final timelapse...")
        if create_timelapse_video():
            # Only clean up frames after successful video creation
            print("🧹 Cleaning up frames after successful timelapse creation...")
            cleanup_timelapse_directory()

finally:
    monitor.stop()
    # Clean up MQTT connection
    if mqtt_client:
        try:
            mqtt_client.publish(
                f"prusa_connect_rtsp/{CAMERA_SLUG}/availability",
                "offline",
                retain=True,
            )
            mqtt_client.loop_stop()
            mqtt_client.disconnect()
        except Exception:
            pass
    print("✅ Work completed")
