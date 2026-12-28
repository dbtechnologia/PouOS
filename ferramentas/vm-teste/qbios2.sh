#!/bin/sh
# qbios.sh bios|uefi  — ISO como CD, serial em arquivo, monitor em socket
rm -f /tmp/mb.sock /tmp/ser.sock
FW=$1
OPTS="-machine q35 -accel tcg,thread=multi -cpu qemu64,+ssse3,+sse4.1,+sse4.2,+popcnt -smp 2 -m 4096 -display none -vga std -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait -netdev user,id=n0 -device virtio-net-pci,netdev=n0 -device qemu-xhci -device usb-kbd -device usb-tablet"
if [ $FW = uefi ]; then cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-b.fd; OPTS="$OPTS -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/vars-b.fd"; fi
exec qemu-system-x86_64 $OPTS -drive if=none,id=c,file=/home/claude/pouiso/pouos-0.1-amd64.final2.iso,format=raw,media=cdrom,readonly=on -device ide-cd,drive=c,bootindex=1
