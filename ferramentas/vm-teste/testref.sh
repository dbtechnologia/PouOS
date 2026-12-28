#!/bin/sh
# testref.sh : relance la VM avec le refind.conf actuel d'efi-arbre et prend 4 captures
cd /home/claude/pouiso
pkill -f qemu-system; sleep 1
O=$((87412*512))
mcopy -o -s -i "pouos-0.1-amd64.iso@@$O" efi-arbre/EFI ::/
cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-r.fd
qemu-system-x86_64 -m 3072 -smp 2 -machine q35 -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/vars-r.fd -drive file=/home/claude/pouiso/pouos-0.1-amd64.iso,format=raw,if=virtio,readonly=on -device qemu-xhci -device usb-tablet -device usb-kbd -vga std -display none -monitor unix:/tmp/mr.sock,server,nowait -serial file:/tmp/serial-r.log >/tmp/q-r.log 2>&1 &
sleep ${1:-40}
sh shot.sh /tmp/mr.sock t >/dev/null
python3 -c "
from PIL import Image; Image.open('/tmp/t.png').resize((640,360)).save('/tmp/ts.png')"
