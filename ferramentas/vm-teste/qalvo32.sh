#!/bin/sh
rm -f /tmp/mb.sock
FW=${1:-bios}
OPTS="-accel tcg -cpu qemu32 -smp 1 -m 3072 -display none -vga std -monitor unix:/tmp/mb.sock,server,nowait -device qemu-xhci -device usb-kbd -device usb-tablet"
if [ $FW = uefi ]; then
  cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-a.fd
  exec qemu-system-x86_64 -machine q35 $OPTS -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/vars-a.fd -drive file=/tmp/alvo.qcow2,format=qcow2,if=ide,index=0 -drive file=/tmp/fat.img,format=raw,if=ide,index=1
fi
exec qemu-system-x86_64 -machine pc $OPTS -drive file=/tmp/alvo.qcow2,format=qcow2,if=ide,index=0 -drive file=/tmp/fat.img,format=raw,if=ide,index=1
