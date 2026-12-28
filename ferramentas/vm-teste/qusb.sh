#!/bin/sh
# qusb.sh : ISO comme clé USB (disque NVMe, débit limité type USB 2.0), UEFI, série en socket
rm -f /tmp/mb.sock /tmp/ser.sock
cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-u.fd
exec qemu-system-x86_64 -machine q35 -accel tcg,thread=multi -cpu qemu64,+ssse3,+sse4.1,+sse4.2,+popcnt -smp 2 -m 4096 -display none -vga std \
 -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 -device qemu-xhci -device usb-kbd -device usb-tablet \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/vars-u.fd \
 -drive if=none,id=u,file=/home/claude/usb.qcow2,format=qcow2,throttling.bps-read=30000000,throttling.bps-write=12000000 -device nvme,drive=u,serial=usb1,bootindex=1
