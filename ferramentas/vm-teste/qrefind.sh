#!/bin/sh
# qrefind.sh [avec_iso] : OVMF, ESP « installée » seule (+ ISO en clé USB si argument)
rm -f /tmp/mr.sock; cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-r.fd
X=""
[ "$1" = img ] && X="-drive if=none,id=iso,file=/tmp/media-test.img,format=raw -device usb-storage,bus=xhci.0,drive=iso,removable=on"
[ "$1" = img ] && set --
[ -n "$1" ] && X="-drive if=none,id=iso,file=/home/claude/pouiso/pouos-0.1-universal.iso,format=raw,readonly=on -device usb-storage,bus=xhci.0,drive=iso,removable=on"
exec qemu-system-x86_64 -machine q35 -accel tcg -m 1024 -display none -vga std -monitor unix:/tmp/mr.sock,server,nowait \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/vars-r.fd \
  -device qemu-xhci,id=xhci -device usb-kbd -device usb-tablet \
  -drive file=/tmp/instesp.img,format=raw,if=none,id=d0 -device ide-hd,drive=d0,bootindex=0 $X
