#!/bin/sh
# qrun.sh MODO : usb (ISO como disco USB com overlay) | cd (ISO como cdrom + disco alvo)
cd /home/claude/pouiso
/usr/bin/rm -f /tmp/ser.sock /tmp/mb.sock
cp -n /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-p.fd
COMMON="-machine q35 -accel tcg,thread=multi -cpu qemu64,+ssse3,+sse4.1,+sse4.2,+popcnt -smp 2 -m 4096 -display none -vga std \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
 -drive if=pflash,format=raw,file=/tmp/vars-p.fd \
 -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 -device qemu-xhci -device usb-kbd -device usb-tablet"
case "$1" in
usb) exec qemu-system-x86_64 $COMMON -drive if=none,id=u,file=/home/claude/usb.qcow2,format=qcow2 -device nvme,drive=u,serial=usb1,bootindex=1 ;;
cd)  exec qemu-system-x86_64 $COMMON -drive if=none,id=c,file=/home/claude/pouiso/pouos-0.1-amd64.iso,format=raw,media=cdrom,readonly=on -device ide-cd,drive=c,bootindex=1 \
      -drive if=none,id=t,file=/home/claude/target.qcow2,format=qcow2 -device nvme,drive=t,serial=tgt ;;
disk) exec qemu-system-x86_64 $COMMON -drive if=none,id=t,file=/home/claude/target.qcow2,format=qcow2 -device nvme,drive=t,serial=tgt,bootindex=1 ;;
esac
