#!/bin/bash
set -euo pipefail
umask 077

# Only the monitor needs this credential. Do not pass it to the daemon.
supervisor_token=${SUPERVISOR_TOKEN:-}
unset SUPERVISOR_TOKEN HASSIO_TOKEN

mkdir -p /data/node
cd /data/node
echo "MeshTadpole USB monitor. Firmware: meshtasticd $(meshtasticd --version)."
if [[ -z "$supervisor_token" ]]; then
    echo "Supervisor discovery unavailable. Manual TCP setup is available."
fi
usb_root=${USB_SYSFS:-/sys/bus/usb/devices}
if [[ ! -d "$usb_root" ]]; then
    echo "USB inventory unavailable. Check the app's USB access." >&2
    exit 1
fi

# Match the CH341 SPI bridge used by the daemon. The daemon reads the
# product string and chooses the actual radio profile. A new device number
# also catches a fast disconnect/reconnect in the same physical port.
scan_usb() {
    local path vendor product number
    found=""
    for path in "$usb_root"/*; do
        [[ -r "$path/idVendor" ]] || continue
        read -r vendor < "$path/idVendor" || continue
        [[ "$vendor" == 1a86 ]] || continue
        read -r product < "$path/idProduct" || continue
        [[ "$product" == 5512 ]] || continue
        read -r number < "$path/devnum" || continue
        if [[ -n "$found" ]]; then
            found=multiple
            return
        fi
        found="$path:$number"
    done
}

# A TCP probe can disconnect the radio's current client. Check the kernel
# listener table instead (4403 = 0x1133, LISTEN = 0x0A).
gateway_ready() {
    # Exit 1 means a successful scan found no listener. A read error is inconclusive.
    awk '$2 ~ /:1133$/ && $4 == "0A" { ready=1 } END { exit !ready }' /proc/net/tcp* 2>/dev/null
}

announce_gateway() {
    # Keep the token out of process arguments and bypass HTTP proxies.
    local response
    response=$(curl --disable --silent --show-error --max-time 3 --noproxy '*' \
        --write-out '\n%{http_code}' --max-filesize 16384 \
        --header @- --header 'Content-Type: application/json' \
        --data '{"service":"meshtastic","config":{"port":4403}}' \
        http://supervisor/discovery <<< "Authorization: Bearer $supervisor_token") || return 1
    [[ "${response##*$'\n'}" == 2?? ]] || return 1
    # Supervisor returns one object with the discovery UUID in hexadecimal.
    jq -se 'length == 1 and (.[0] | .result == "ok" and
        (.data.uuid | test("^[0-9a-fA-F]{32}\\z")))' \
        <<< "${response%$'\n'*}" >/dev/null 2>&1
}

report_radio() {
    local product=""
    if [[ -r "$1/product" ]]; then
        read -r product < "$1/product" || product=""
    fi
    # This bridge is also used by programmers. The daemon selects the actual profile.
    case "${product^^}" in
        MESHSTICK*|MESHTOAD*|MESHTADPOLE*)
            echo "USB radio product: ${product//[^a-zA-Z0-9 ._-]/?}. Check the autoconf line for the selected profile." ;;
        *) echo "USB radio model unknown. Check the daemon's autoconf output and factory USB programming." ;;
    esac
}

# meshtasticd 2.7.26 resets unreadable preferences to defaults. Check the
# wire format and required top-level fields before it can rewrite the files.
valid_prefs() {
    local file="prefs/$1.proto"
    [[ -f "$file" && -s "$file" && ! -L "$file" ]] || return 1
    protoc --decode_raw < "$file" 2>/dev/null | awk -v version="$2:" -v field="$3" '
        $1 == version && $2 == 24 && /^[0-9]/ { current=1 }
        $1 == field && /^[0-9]/ { present=1 }
        END { exit !(current && present) }'
}

check_prefs() {
    [[ ! -L prefs ]] || return 1
    if [[ -e /data/radio.sha256 || -e /data/config.saved || -e prefs ]]; then
        valid_prefs device 8 2 && valid_prefs channels 2 1 || return 1
    fi
    # A factory-new node may have no saved radio config until the first edit.
    if [[ -e prefs/config.proto || -e /data/config.saved ]]; then
        valid_prefs config 8 6 || return 1
    fi
    if [[ -e prefs/module.proto ]]; then
        valid_prefs module 8 1 || return 1
    fi
}

check_radio() {
    local serial product
    if ! read -r serial 2>/dev/null < "$1/serial" || [[ -z "$serial" ]] ||
       ! read -r product 2>/dev/null < "$1/product" || [[ -z "$product" ]]; then
        echo "Cannot identify this USB radio. Check factory programming and USB access. Startup paused."
        return 1
    fi
    radio_id=$(printf '%s\0%s' "$product" "$serial" | sha256sum) || return 1
    radio_id=${radio_id%% *}
    if [[ -e /data/radio.sha256 && "$(< /data/radio.sha256)" != "$radio_id" ]]; then
        echo "Different USB radio detected. Reconnect the original radio. Saved settings were left untouched."
        return 1
    fi
    if ! check_prefs; then
        echo "Missing or invalid saved preferences. Startup paused. Stop the app and restore a known-good backup."
        return 1
    fi
}

pid=""
stop_node() {
    [[ -n "$pid" ]] || return 0
    kill -TERM "$pid" 2>/dev/null || true
    # A stopped process needs to resume to handle SIGTERM and flush its settings.
    kill -CONT "$pid" 2>/dev/null || true
    for _ in {1..20}; do
        kill -0 "$pid" 2>/dev/null || break
        sleep 0.2
    done
    kill -KILL "$pid" 2>/dev/null || true
    wait "$pid" || true
    pid=""
}
trap 'stop_node; exit 0' TERM INT

# Test containers shorten these intervals. No settings or secrets come from the radio.
stall_timeout=${STALL_TIMEOUT_SECONDS:-90}
refresh_interval=${DISCOVERY_REFRESH_SECONDS:-300}
retry_interval=${DISCOVERY_RETRY_SECONDS:-30}
for interval in "$stall_timeout" "$refresh_interval" "$retry_interval"; do
    [[ "$interval" =~ ^[1-9][0-9]{0,4}$ ]] || exit 1
done

refresh_discovery() {
    # Supervisor deduplicates the same service and configuration. Refresh it
    # after a restart without deleting the user's discovery on USB loss.
    if announce_gateway; then
        if [[ "$announced" == false ]]; then
            echo "Announced Meshtastic gateway to Supervisor."
            announced=true
        fi
        announce_at=$((SECONDS + refresh_interval))
    else
        announced=false
        announce_at=$((SECONDS + retry_interval))
        echo "Supervisor discovery failed. Retrying in $retry_interval seconds. Manual TCP setup is available."
    fi
}

monitor_node() {
    local switches progressing=true
    # Even when the mesh is quiet the firmware main loop regularly yields.
    # Do not infer a hang from a missing counter or from a lack of messages.
    switches=$(awk '
        /^State:/ && $2 ~ /^[TtZX]$/ {print "stopped"; exit}
        /^voluntary_ctxt_switches:/ {print $2}
    ' "/proc/$pid/status" 2>/dev/null) || switches=""
    if [[ "$switches" == stopped || ( -n "$switches" && "$switches" == "$last_switches" ) ]]; then
        # A frozen process can keep a listening socket until the watchdog fires.
        progressing=false
    else
        last_switches=$switches
        active_at=$SECONDS
    fi
    if gateway_ready; then
        if [[ "$ready" != true ]]; then
            if [[ ! -e /data/radio.sha256 ]]; then
                printf '%s\n' "$radio_id" > /data/radio.tmp
                mv /data/radio.tmp /data/radio.sha256
            fi
            remember_config
            echo "Meshtastic TCP gateway listening on port 4403."
            ready=true
        fi
        listening_at=$SECONDS
    elif (( $? > 1 )); then
        if [[ "$ready" != unknown ]]; then
            echo "Cannot inspect TCP listeners. Pausing discovery and the port check until access returns."
        fi
        ready=unknown
        listening_at=$SECONDS
    else
        ready=false
    fi

    if (( SECONDS - listening_at >= stall_timeout )); then
        echo "TCP port 4403 has not been listening for ${stall_timeout}s. Restarting meshtasticd."
    elif (( SECONDS - active_at >= stall_timeout )); then
        echo "No daemon scheduling progress for ${stall_timeout}s. Restarting meshtasticd."
    else
        if [[ "$ready" == true && "$progressing" == true && -n "$supervisor_token" && $SECONDS -ge $announce_at ]]; then
            refresh_discovery
        fi
        return 0
    fi
    stop_node
    retry_at=$((SECONDS + 10))
}

remember_config() {
    if [[ -s prefs/config.proto && ! -e /data/config.saved ]]; then
        touch /data/config.saved
    fi
}

last=initial
retry_at=0
while true; do
    scan_usb
    if [[ -n "$pid" ]]; then remember_config; fi
    if [[ "$last" != "$found" ]]; then
        stop_node
        last="$found"
        blocked=false
        retry_at=0
        case "$found" in
            "") echo "Waiting for MeshTadpole USB. Attach the antenna before plugging it in." ;;
            multiple) echo "Multiple CH341 SPI devices found. Connect just one MeshTadpole." ;;
            *)
                echo "CH341 SPI device detected. Checking the MeshTadpole profile."
                report_radio "${found%:*}" ;;
        esac
    fi

    if [[ -n "$pid" ]] && ! kill -0 "$pid" 2>/dev/null; then
        status=0
        wait "$pid" || status=$?
        pid=""
        retry_at=$((SECONDS + 10))
        echo "meshtasticd exited ($status). Retrying in 10 seconds if still attached."
    fi
    if [[ -n "$found" && "$found" != multiple && -z "$pid" && "$blocked" == false && $SECONDS -ge $retry_at ]]; then
        if ! check_radio "${found%:*}"; then
            blocked=true
            continue
        fi
        echo "Starting meshtasticd on internal TCP port 4403."
        stdbuf -oL -eL meshtasticd --config=/etc/meshtasticd/config.yaml --fsdir=/data/node &
        pid=$!
        announce_at=0
        announced=false
        ready=false
        listening_at=$SECONDS
        active_at=$SECONDS
        last_switches=""
    fi
    if [[ -n "$pid" ]]; then
        monitor_node
    fi
    sleep 2
done
