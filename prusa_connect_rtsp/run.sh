#!/usr/bin/with-contenv bashio

CONFIG_PATH=/data/options.json
FINGERPRINT_DIR=/data/fingerprints
PIDS=()

# Create fingerprint storage directory
mkdir -p "$FINGERPRINT_DIR"

# Test Python and dependencies
bashio::log.info "Testing Python environment..."
if ! python3 -c "import cv2; import requests; print('Dependencies OK')" 2>&1; then
    bashio::log.error "Python dependencies failed to load!"
    bashio::log.error "Try rebuilding the addon."
    exit 1
fi
bashio::log.info "Python environment ready"

# Detect MQTT broker from Home Assistant services
if bashio::services.available "mqtt"; then
    MQTT_HOST=$(bashio::services mqtt "host")
    MQTT_PORT=$(bashio::services mqtt "port")
    MQTT_USER=$(bashio::services mqtt "username")
    MQTT_PASS=$(bashio::services mqtt "password")
    bashio::log.info "MQTT broker found at ${MQTT_HOST}:${MQTT_PORT}"
    export MQTT_HOST MQTT_PORT MQTT_USER MQTT_PASS
else
    bashio::log.warning "MQTT broker not available - camera entities will not be created in Home Assistant"
    bashio::log.warning "Install Mosquitto broker addon for HA camera entity support"
fi

# Get number of cameras
CAMERAS_COUNT=$(jq '.cameras | length' $CONFIG_PATH)
bashio::log.info "Found ${CAMERAS_COUNT} camera(s) configured"

# Iterate over each camera
for (( i=0; i<CAMERAS_COUNT; i++ )); do
    CAMERA_NAME=$(jq -r ".cameras[$i].name" $CONFIG_PATH)
    CAMERA_SLUG="${CAMERA_NAME// /_}"

    # Resolve identity by token, migrating the old name-based file if present.
    if ! FINGERPRINT=$(python3 /fingerprints.py "$CONFIG_PATH" "$i" "$FINGERPRINT_DIR"); then
        bashio::log.error "Cannot resolve camera fingerprint"
        continue
    fi

    # Export environment variables for Python script
    export CAMERA_NAME="$CAMERA_NAME"
    export CAMERA_SLUG="$CAMERA_SLUG"
    export RTSP_URL=$(jq -r ".cameras[$i].rtsp_url" $CONFIG_PATH)
    export TOKEN=$(jq -r ".cameras[$i].token" $CONFIG_PATH)
    export FINGERPRINT
    export CAMERA_TYPE=$(jq -r ".cameras[$i].camera_type // \"LINK\"" "$CONFIG_PATH")
    export CAMERA_MANUFACTURER=$(jq -r ".cameras[$i].manufacturer // \"Community\"" "$CONFIG_PATH")
    export CAMERA_MODEL=$(jq -r ".cameras[$i].model // \"Home Assistant RTSP bridge\"" "$CONFIG_PATH")
    export CAMERA_ROTATION_MODE=$(jq -r ".cameras[$i].rotation_mode // \"LOCAL\"" "$CONFIG_PATH")
    export CAMERA_ROTATION=$(jq -r ".cameras[$i].rotation // \"0\"" "$CONFIG_PATH")
    export UPLOAD_INTERVAL=$(jq -r ".cameras[$i].upload_interval // 10" $CONFIG_PATH)
    export MQTT_ENABLED=$(jq -r ".cameras[$i] | if .mqtt_enabled == null then true else .mqtt_enabled end" "$CONFIG_PATH")
    export MQTT_UPLOAD_INTERVAL=$(jq -r ".cameras[$i].mqtt_upload_interval // empty" "$CONFIG_PATH")
    export MQTT_READY_UPLOAD_INTERVAL=$(jq -r ".cameras[$i].mqtt_ready_upload_interval // 300" "$CONFIG_PATH")
    export ENABLE_TIMELAPSE=$(jq -r ".cameras[$i].timelapse_enabled // false" $CONFIG_PATH)
    export TIMELAPSE_SAVE_INTERVAL=$(jq -r ".cameras[$i].timelapse_save_interval // 30" $CONFIG_PATH)
    export TIMELAPSE_FPS=$(jq -r ".cameras[$i].timelapse_fps // 24" $CONFIG_PATH)
    export PRUSALINK_URL=$(jq -r ".cameras[$i].prusalink_url // \"\"" "$CONFIG_PATH")
    export PRUSALINK_USERNAME=$(jq -r ".cameras[$i].prusalink_username // \"\"" "$CONFIG_PATH")
    export PRUSALINK_PASSWORD=$(jq -r ".cameras[$i].prusalink_password // \"\"" "$CONFIG_PATH")
    export PRUSALINK_API_KEY=$(jq -r ".cameras[$i].prusalink_api_key // \"\"" "$CONFIG_PATH")
    export PRINTER_STATUS_CHECK_INTERVAL=$(jq -r ".cameras[$i].printer_status_check_interval // 10" "$CONFIG_PATH")
    export READY_UPLOAD_INTERVAL=$(jq -r ".cameras[$i].ready_upload_interval // 300" "$CONFIG_PATH")
    export TIMELAPSE_DIR="/share/prusa_connect_rtsp/${CAMERA_SLUG}"

    mkdir -p "$TIMELAPSE_DIR"

    # Mask any credentials embedded in the RTSP URL before logging it.
    # Host/port/path stay visible so connection problems remain diagnosable.
    RTSP_URL_SAFE=$(echo "$RTSP_URL" | sed 's|://[^/@]*@|://***:***@|')

    # Log only allowlisted settings. Strip URL credentials, query and fragment.
    PRUSALINK_URL_SAFE=$(printf "%s" "$PRUSALINK_URL" | sed 's|://[^/]*@|://***:***@|; s|[?#].*$||')
    RTSP_URL_SAFE=$(printf "%s" "$RTSP_URL_SAFE" | sed 's|[?#].*$||')

    # Log configuration details
    bashio::log.info "-------------------------------------------"
    bashio::log.info "Camera ${i}: ${CAMERA_NAME}"
    bashio::log.info "  RTSP URL: ${RTSP_URL_SAFE}"
    if [[ "$(jq -r ".cameras[$i].show_fingerprint_in_log // false" "$CONFIG_PATH")" == "true" ]]; then
        bashio::log.info "  Camera fingerprint: ${FINGERPRINT}"
        bashio::log.info "  Save this fingerprint securely for future reinstallation or recovery."
    else
        bashio::log.info "  Fingerprint: configured (hidden)"
    fi
    bashio::log.info "  Camera type: ${CAMERA_TYPE}"
    bashio::log.info "  Manufacturer: ${CAMERA_MANUFACTURER:-<empty>}"
    bashio::log.info "  Model: ${CAMERA_MODEL:-<empty>}"
    bashio::log.info "  Rotation: ${CAMERA_ROTATION_MODE} ${CAMERA_ROTATION} degrees"
    bashio::log.info "  Upload interval: ${UPLOAD_INTERVAL%s}s"
    bashio::log.info "  Non-printing upload interval: ${READY_UPLOAD_INTERVAL}s"
    if [[ -n "$PRUSALINK_URL" ]]; then
        bashio::log.info "  PrusaLink monitoring: enabled"
        bashio::log.info "  PrusaLink URL: ${PRUSALINK_URL_SAFE}"
    else
        bashio::log.info "  PrusaLink monitoring: disabled"
    fi
    bashio::log.info "  Printer status check interval: ${PRINTER_STATUS_CHECK_INTERVAL}s"
    bashio::log.info "  MQTT enabled: ${MQTT_ENABLED}"
    bashio::log.info "  MQTT interval: ${MQTT_UPLOAD_INTERVAL:-${UPLOAD_INTERVAL%s}}s"
    bashio::log.info "  MQTT non-printing interval: ${MQTT_READY_UPLOAD_INTERVAL}s"
    bashio::log.info "  Timelapse: ${ENABLE_TIMELAPSE}"
    bashio::log.info "  Timelapse save interval: ${TIMELAPSE_SAVE_INTERVAL}s"
    bashio::log.info "  Timelapse FPS: ${TIMELAPSE_FPS}"
    bashio::log.info "  Timelapse directory: ${TIMELAPSE_DIR}"
    bashio::log.info "-------------------------------------------"

    bashio::log.info "Starting camera: ${CAMERA_NAME}"
    # Use unbuffered Python output (-u) for real-time logging
    python3 -u /main.py 2>&1 | while IFS= read -r line; do
        bashio::log.info "[${CAMERA_NAME}] ${line}"
    done &
    PIDS+=($!)
done

# Wait for all processes
wait "${PIDS[@]}"
