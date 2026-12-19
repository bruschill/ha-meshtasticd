#!/bin/bash
set -eu
umask 077

mkdir -p /data/node
cd /data/node
echo "MeshTadpole USB monitor for meshtasticd $(meshtasticd --version)"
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
            *) echo "CH341 SPI device detected. Checking the MeshTadpole profile." ;;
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
    fi
    sleep 2
done
