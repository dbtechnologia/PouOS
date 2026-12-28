#!/bin/sh
# qlive.sh : BIOS ; support pouOS = clé USB (EHCI, overlay /tmp/usbov.qcow2) ; disque interne vide (IDE) ; série horodatée
rm -f /tmp/mb.sock /tmp/ser.sock
exec qemu-system-x86_64 -machine pc -accel tcg -cpu ${CPU:-qemu64} -smp 2 -m 4096 -display none -vga std \
  -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait \
  -netdev user,id=n0 -device e1000,netdev=n0 -device usb-ehci,id=ehci -device qemu-xhci,id=xhci -device usb-kbd,bus=xhci.0 -device usb-tablet,bus=xhci.0 \
  -drive if=none,id=media,file=/tmp/usbov.qcow2,format=qcow2 -device usb-storage,bus=ehci.0,drive=media,removable=on,bootindex=0 \
  -drive if=none,id=hd,file=/tmp/hd.qcow2,format=qcow2 -device ide-hd,drive=hd,bus=ide.0,unit=0
