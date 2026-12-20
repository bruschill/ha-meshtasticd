#!/bin/bash
# Run inside the compiler stage with no host USB devices. Substitute only
# the kernel USB request. The input file contains the device and string bytes.
set -euo pipefail
cd /tmp
gcc -Wall -Wextra -Werror tadpole-product.c -x c -o check-product - <<'C'
#include <linux/usbdevice_fs.h>
#include <stdarg.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <unistd.h>

int ioctl(int fd, unsigned long cmd, ...) {
    va_list args;
    va_start(args, cmd);
    struct usbdevfs_ctrltransfer *req = va_arg(args, struct usbdevfs_ctrltransfer *);
    va_end(args);
    if (cmd != USBDEVFS_CONTROL || req->bRequestType != 0x80 ||
        req->bRequest != 6 || req->wValue != 0x302 || req->wIndex != 0x0409 ||
        req->timeout == 0 || req->wLength > 255)
        return -1;
    return getenv("FAIL_TRANSFER") ? -1 : read(fd, req->data, req->wLength);
}
C
fixture() {
    printf '\x12\x01\x10\x01\xff\x00\x00\x08\x86\x1a%b\x02\x01\x00\x02\x03\x01%b' "$1" "$2" > device
}
check() {
    local status=0
    ./check-product device >output 2>errors || status=$?
    test "$status" = "$1"
    test ! -s errors
    if [[ $status == 0 ]]; then
        test "$(<output)" = MESHTOAD
    else
        test ! -s output
    fi
}
check 2  # Device node not present yet.
for label in 'MESHTOAD\0' 'MESHTOAD\0PRIVATE'; do
    fixture '\x12\x55' "$label"
    check 0
done
for label in '' MESHTOAD 'MESHTOADX\0' 'PROGRAMMER\0'; do
    fixture '\x12\x55' "$label"
    check 1
done
fixture '\x23\x75' 'MESHTOAD\0'
check 1
fixture '\x12\x55' 'MESHTOAD\0'
FAIL_TRANSFER=1 check 2
truncate -s 17 device
check 1
fixture '\x12\x55' 'MESHTOAD\0'
printf '\0' | dd of=device bs=1 seek=15 conv=notrunc status=none
check 1  # Missing product index.
echo 'PASS: exact factory label, hidden suffix, missing device, malformed and unknown descriptors'
