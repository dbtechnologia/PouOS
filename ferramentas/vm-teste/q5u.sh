#!/bin/sh
# qcomb.sh bios|uefi CPU [SMP] : ISO universelle comme clé USB (surcouche qcow2), série en socket
rm -f /tmp/mb.sock /tmp/ser.sock
FW=${1:-bios}; CPU=${2:-qemu64}; SMP=${3:-1}
ISO=/home/claude/pouiso/pouos-0.1-universal.iso
Q=/home/claude/comb.qcow2
OPTS="-accel tcg -cpu $CPU -smp $SMP -m 3072 -display none -vga std -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait -netdev user,id=n0 -device e1000,netdev=n0 -device qemu-xhci -device usb-kbd -device usb-tablet"
if [ $FW = uefi ]; then
  cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-c.fd
  exec qemu-system-x86_64 -machine q35 $OPTS -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/vars-c.fd \
    -drive if=none,id=iso,file=/home/claude/pouiso/pouos-0.1-universal.iso,format=raw,readonly=on -device ide-cd,drive=iso,bus=ide.0,bootindex=0 -drive file=/tmp/alvo.qcow2,format=qcow2,if=none,id=alvo -device ide-hd,drive=alvo,bus=ide.1 -drive file=/tmp/fat.img,format=raw,if=none,id=fat -device ide-hd,drive=fat,bus=ide.2
fi
exec qemu-system-x86_64 -machine pc $OPTS -drive if=none,id=iso,file=/home/claude/pouiso/pouos-0.1-universal.iso,format=raw,readonly=on -device ide-cd,drive=iso,bus=ide.1,unit=0 -drive file=/tmp/alvo.qcow2,format=qcow2,if=ide,index=0 -drive file=/tmp/fat.img,format=raw,if=ide,index=1 
