#!/bin/sh
# q6usb.sh CPU [sans_iso] : BIOS ; ISO en clé USB (da0) ; cible = clé USB amovible (qcow2) ; fat = ada0
rm -f /tmp/mb.sock /tmp/ser.sock
CPU=${1:-qemu64}
ISO="-drive if=none,id=iso,file=/home/claude/pouiso/pouos-0.1-universal.iso,format=raw,readonly=on -device usb-storage,bus=xhci.0,drive=iso,removable=on,bootindex=0"
[ "$2" = sans_iso ] && ISO=""
exec qemu-system-x86_64 -machine pc -accel tcg -cpu $CPU -smp 2 -m 3072 -display none -vga std \
  -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait \
  -netdev user,id=n0 -device e1000,netdev=n0 -device qemu-xhci,id=xhci -device usb-kbd -device usb-mouse \
  $ISO -drive if=none,id=cible,file=/tmp/alvo.qcow2,format=qcow2 -device usb-storage,bus=xhci.0,drive=cible,removable=on,bootindex=1 \
  -drive file=/tmp/fat.img,format=raw,if=ide,index=0
