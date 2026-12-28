#!/bin/sh
cd /home/claude/pouiso
rm -f /tmp/ser.sock /tmp/mb.sock
cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-a.fd
exec qemu-system-x86_64 -machine q35 -accel tcg,thread=multi -cpu qemu64,+ssse3,+sse4.1,+sse4.2,+popcnt -smp 2 -m 4096 -display none -vga std \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/vars-a.fd \
 -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 -device qemu-xhci -device usb-kbd -device usb-tablet \
 -drive if=none,id=c,file=/home/claude/pouiso/pouos-0.1-amd64.iso,format=raw,media=cdrom,readonly=on -device ide-cd,drive=c,bootindex=1 \
 -drive if=none,id=x,file=/home/claude/apps.tar,format=raw,readonly=on -device nvme,drive=x,serial=apps
