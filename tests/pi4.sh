#!/bin/bash
# QEMU's Cortex-A72 includes optional instructions absent on the Pi 4.
# Inspect the decoder path with a synthetic device message and version 24.
set -euo pipefail
printf '\022\002\010\001\100\030' |
    /qemu -cpu cortex-a72 -d in_asm -D /tmp/trace /usr/bin/protoc --decode_raw |
    grep -x '8: 24'
grep -q 'IN:' /tmp/trace
if grep -Ei -m1 '\b(aes[a-z]+|sha[0-9a-z]+|pmull2?)\s' /tmp/trace; then
    echo "Decoder used instructions unavailable on Raspberry Pi 4."
    exit 1
fi
