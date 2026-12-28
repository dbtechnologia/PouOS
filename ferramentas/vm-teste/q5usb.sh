#!/bin/sh
# q5usb.sh CPU : ISO universelle en clé USB lecture seule (BIOS), alvo=ada0, fat=ada1
rm -f /tmp/mb.sock /tmp/ser.sock
CPU=${1:-qemu32}
exec qemu-system-x86_64 -machine pc -accel tcg -cpu $CPU -smp 1 -m 3072 -display none -vga std \
  -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait \
  -netdev user,id=n0 -device e1000,netdev=n0 -device qemu-xhci,id=xhci -device usb-kbd -device usb-mouse \
  -drive if=none,id=iso,file=/home/claude/pouiso/pouos-0.1-universal.iso,format=raw,readonly=on \
  -device usb-storage,bus=xhci.0,drive=iso,removable=on,bootindex=0 \
  -drive file=/tmp/alvo.qcow2,format=qcow2,if=ide,index=0 -drive file=/tmp/fat.img,format=raw,if=ide,index=1
