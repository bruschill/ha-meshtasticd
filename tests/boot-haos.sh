#!/bin/bash
set -euo pipefail
umask 077
# Called in a new, private directory with a verified, read-only base image.
base=$1
port=$2
case "$(uname -s)-$(uname -m)" in
    Darwin-arm64)
        qemu="qemu-system-aarch64"
        machine=virt,accel=hvf
        firmware=$(brew --prefix qemu)/share/qemu
        code=$firmware/edk2-aarch64-code.fd
        vars=$firmware/edk2-aarch64-vars.fd ;;
    Linux-x86_64)
        qemu="qemu-system-x86_64"
        machine=q35,accel=kvm
        code=/usr/share/OVMF/OVMF_CODE_4M.fd
        vars=/usr/share/OVMF/OVMF_VARS_4M.fd ;;
    *) exit 1 ;;
esac
ssh-keygen -q -t ed25519 -N '' -C tadpole-lab -f key
mformat -i config.img -C -T 32768 -v CONFIG ::
mcopy -i config.img key.pub ::authorized_keys
qemu-img create -q -f qcow2 -F qcow2 -b "$base" guest.qcow2
cp "$vars" vars.fd
exec "$qemu" -name tadpole-haos -nodefaults -display none -monitor none \
    -machine "$machine" -cpu host -smp 2 -m 4096 \
    -drive "if=pflash,unit=0,format=raw,readonly=on,file=$code" \
    -drive if=pflash,unit=1,format=raw,file=vars.fd \
    -drive if=none,format=qcow2,file=guest.qcow2,id=os -device virtio-blk-pci,drive=os,bootindex=1 \
    -device qemu-xhci -drive if=none,format=raw,file=config.img,id=config -device usb-storage,drive=config \
    -netdev "user,id=nat,ipv6=off,hostfwd=tcp:127.0.0.1:$port-:22222" -device virtio-net-pci,netdev=nat \
    -device virtio-rng-pci -serial file:console.log
