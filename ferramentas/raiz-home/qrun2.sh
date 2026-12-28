#!/bin/sh
# qrun2.sh FW(uefi|bios) MODO(cd|disk) [vars-fraiches] — cible: /home/claude/target.qcow2
cd /home/claude/pouiso
rm -f /tmp/ser.sock /tmp/mb.sock
FW=$1; MODE=$2
COMMON="-machine q35 -accel tcg,thread=multi -cpu qemu64,+ssse3,+sse4.1,+sse4.2,+popcnt -smp 2 -m 4096 -display none -vga std \
 -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 -device qemu-xhci -device usb-kbd -device usb-tablet"
if [ $FW = uefi ]; then
  [ "$3" = fresh ] && cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-t.fd
  [ -f /tmp/vars-t.fd ] || cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-t.fd
  COMMON="$COMMON -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/vars-t.fd"
fi
TGT="-drive if=none,id=t,file=/home/claude/target.qcow2,format=qcow2 -device nvme,drive=t,serial=tgt"
if [ $MODE = cd ]; then
  exec qemu-system-x86_64 $COMMON -drive if=none,id=c,file=/home/claude/pouiso/pouos-0.1-amd64.iso,format=raw,media=cdrom,readonly=on -device ide-cd,drive=c,bootindex=1 $TGT,bootindex=2
else
  if [ "$SATA" = 1 ]; then exec qemu-system-x86_64 $COMMON -drive if=none,id=t,file=/home/claude/target.qcow2,format=qcow2 -device ide-hd,drive=t,bootindex=1; fi
  exec qemu-system-x86_64 $COMMON $TGT,bootindex=1
fi
