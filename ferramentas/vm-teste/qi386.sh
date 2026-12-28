#!/bin/sh
# qi386.sh [cd|usb] [cpu] : edição i386 (BIOS) ; cd = ISO como CD ; usb = ISO como disco (híbrido GPT)
rm -f /tmp/mb.sock /tmp/ser.sock
MODE=${1:-cd}; CPU=${2:-pentium3}
ISO=${ISO:-/home/claude/pou-build/_build-i386/pouos-legere-0.1-i386.iso}
OPTS="-machine pc -accel ${ACCEL:-tcg} -cpu $CPU -smp ${SMP:-1} -m 2048 -display none -vga std -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait -netdev user,id=n0 -device e1000,netdev=n0 -device qemu-xhci -device usb-kbd -device usb-tablet"
if [ $MODE = cd ]; then
  exec qemu-system-i386 $OPTS -drive if=none,id=c,file=$ISO,format=raw,media=cdrom,readonly=on -device ahci,id=ahci0 -device ide-cd,drive=c,bus=ahci0.0,bootindex=1
else
  [ -f /home/claude/usb386.qcow2 ] || qemu-img create -f qcow2 -b $ISO -F raw /home/claude/usb386.qcow2 20G >/dev/null
  exec qemu-system-i386 $OPTS -drive if=none,id=u,file=/home/claude/usb386.qcow2,format=qcow2,throttling.bps-read=30000000,throttling.bps-write=12000000 -device usb-storage,drive=u,bootindex=1
fi
