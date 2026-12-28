#!/bin/sh
# q8.sh MODE : UEFI (OVMF) ; MODE=inst : ISO (disque SATA) + cible clé USB amovible ; seul : cible seule (NVRAM vierge)
#              inst-boot : cible d'abord, ISO branché
rm -f /tmp/mb.sock /tmp/ser.sock
M=${1:-inst}
[ "$M" = inst ] || [ "$M" = seul ] && cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-8.fd
ISO="-drive if=none,id=iso,file=/tmp/isoov.qcow2,format=qcow2 -device ide-hd,drive=iso,bus=ide.0,bootindex=0"
CIB="-drive if=none,id=cible,file=/tmp/alvo.qcow2,format=qcow2 -device ide-hd,bus=ide.2,drive=cible,bootindex=1"
case $M in
seul) ISO="" ;;
inst-boot) ISO="$(echo "$ISO" | sed s/bootindex=0/bootindex=2/)" ;;
esac
exec qemu-system-x86_64 -machine q35 -accel tcg -cpu qemu64 -smp 1 -m 3072 -display none -vga std \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/vars-8.fd \
  -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait \
  -netdev user,id=n0 -device e1000,netdev=n0 -device qemu-xhci,id=xhci -device usb-kbd -device usb-tablet \
  $ISO $CIB -drive file=/tmp/fat.img,format=raw,if=none,id=fat -device ide-hd,drive=fat,bus=ide.1
