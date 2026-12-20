#!/bin/bash
set -eu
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
    awk '$2 ~ /:1133$/ && $4 == "0A" { ready=1 } END { exit !ready }' /proc/net/tcp*
}

announce_gateway() {
    # Keep the token out of process arguments and bypass HTTP proxies.
    local status
    status=$(curl --disable --silent --show-error --max-time 3 --noproxy '*' \
        --write-out '%{http_code}' \
        --output /dev/null --header @- --header 'Content-Type: application/json' \
        --data '{"service":"meshtastic","config":{"port":4403}}' \
        http://supervisor/discovery <<< "Authorization: Bearer $supervisor_token") || return 1
    [[ "$status" == 2?? ]]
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

pid=""
stop_node() {
    [[ -n "$pid" ]] || return 0
    kill -TERM "$pid" 2>/dev/null || true
    for _ in {1..20}; do
        kill -0 "$pid" 2>/dev/null || break
        sleep 0.2
    done
    kill -KILL "$pid" 2>/dev/null || true
    wait "$pid" || true
    pid=""
}
trap 'stop_node; exit 0' TERM INT

last=initial
retry_at=0
while true; do
    scan_usb
    if [[ "$last" != "$found" ]]; then
        stop_node
        last="$found"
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
    if [[ -n "$found" && "$found" != multiple && -z "$pid" && $SECONDS -ge $retry_at ]]; then
        echo "Starting meshtasticd on internal TCP port 4403."
        stdbuf -oL -eL meshtasticd --config=/etc/meshtasticd/config.yaml --fsdir=/data/node &
        pid=$!
        announce_at=0
        announced=false
        ready=false
    fi
    if [[ -n "$pid" && "$ready" == false ]] && gateway_ready; then
        ready=true
        echo "Meshtastic TCP gateway listening on port 4403."
    fi
    if [[ -n "$pid" && "$ready" == true && -n "$supervisor_token" && "$announced" == false && $SECONDS -ge $announce_at ]] && gateway_ready; then
        if announce_gateway; then
            announced=true
            echo "Announced Meshtastic gateway to Supervisor."
        else
            announce_at=$((SECONDS + 30))
            echo "Supervisor discovery failed. Retrying in 30 seconds. Manual TCP setup is available."
        fi
    fi
    sleep 2
done
