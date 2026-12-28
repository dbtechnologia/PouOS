#!/bin/sh
rm -f /tmp/mr.sock; cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-m.fd
exec qemu-system-x86_64 -machine q35 -accel tcg -m 1024 -display none -vga std -monitor unix:/tmp/mr.sock,server,nowait \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/vars-m.fd \
  -device qemu-xhci,id=xhci -device usb-kbd -device usb-tablet -drive file=${1:-/tmp/media-test.img},format=raw,if=none,id=d0 -device ide-hd,drive=d0,bootindex=0
