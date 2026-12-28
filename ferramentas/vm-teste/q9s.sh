#!/bin/sh
# q9.sh [CPU] : BIOS ; ISO = disque IDE (ada0, overlay), cible = clé USB amovible (da0), fat = ada1
rm -f /tmp/mb.sock /tmp/ser.sock
exec qemu-system-x86_64 -machine pc -accel tcg -cpu ${1:-qemu64} -smp 1 -m 3072 -display none -vga std \
  -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait \
  -netdev user,id=n0 -device e1000,netdev=n0 -device qemu-xhci,id=xhci -device usb-kbd -device usb-tablet \
  \
  -drive if=none,id=cible,file=/tmp/alvo.qcow2,format=qcow2 -device usb-ehci,id=ehci -device usb-storage,bus=ehci.0,drive=cible,removable=on,bootindex=0 \
  -drive file=/tmp/fat.img,format=raw,if=none,id=fat -device ide-hd,drive=fat,bus=ide.1,unit=0
