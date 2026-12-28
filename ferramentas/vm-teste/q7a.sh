#!/bin/sh
# q7.sh MODE : BIOS ; MODE=sd  : ISO en disque IDE (ada0), cible = carte SD (sdhci, qcow2), fat = ada1
#              MODE=usb : idem, cible = clé USB amovible
#              MODE=seul-usb : cible clé USB seule (démarrage du système installé sans support)
rm -f /tmp/mb.sock /tmp/ser.sock
M=${1:-sd}; CPU=${2:-qemu64}
ISO="-drive if=none,id=iso,file=/tmp/isoov.qcow2,format=qcow2 -device ide-hd,drive=iso,bus=ide.0,unit=0,bootindex=0"
case $M in
sd) CIB="-device sdhci-pci -device sd-card,drive=cible" ;;
ide) CIB="-device ide-hd,drive=cible,bus=ide.1,unit=1" ;;
ide-inst) CIB="-device ide-hd,drive=cible,bus=ide.1,unit=1,bootindex=0"; ISO="$(echo "$ISO" | sed s/bootindex=0/bootindex=1/)" ;;
seul-sd) CIB="-device sdhci-pci -device sd-card,drive=cible" ;;
seul-ide) CIB="-device ide-hd,drive=cible,bus=ide.0,unit=0,bootindex=0" ;;
usb|seul-usb) CIB="-device usb-storage,bus=xhci.0,drive=cible,removable=on,bootindex=1" ;;
esac
case $M in seul-*) ISO="" ;; esac
exec qemu-system-x86_64 -machine pc -accel tcg -cpu $CPU -smp 1 -m 3072 -display none -vga std \
  -serial unix:/tmp/ser.sock,server,nowait -monitor unix:/tmp/mb.sock,server,nowait \
  -netdev user,id=n0 -device e1000,netdev=n0 -audiodev none,id=snd0 -device intel-hda -device hda-duplex,audiodev=snd0 -device qemu-xhci,id=xhci -device usb-kbd -device usb-mouse \
  $ISO -drive if=none,id=cible,file=/tmp/alvo.qcow2,format=qcow2 $CIB \
  -drive file=/tmp/fat.img,format=raw,if=none,id=fat -device ide-hd,drive=fat,bus=ide.1,unit=0
