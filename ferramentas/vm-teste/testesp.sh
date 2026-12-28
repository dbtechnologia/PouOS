#!/bin/sh
# Test du menu seul : petite image FAT inscriptible avec efi-arbre
cd /home/claude/pouiso; pkill -f qemu-system; sleep 1
rm -f /tmp/esp.img; mkfs.fat -C -n EFISYS /tmp/esp.img 20480 >/dev/null
mcopy -s -i /tmp/esp.img efi-arbre/EFI ::/
cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/vars-e.fd
qemu-system-x86_64 -m 1024 -machine q35 -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/vars-e.fd -drive file=/tmp/esp.img,format=raw,if=virtio -device qemu-xhci -device ${DEV:-usb-mouse} -device usb-kbd -vga std -display none -monitor unix:/tmp/mr.sock,server,nowait >/tmp/q-e.log 2>&1 &
sleep ${1:-30}
sh shot.sh /tmp/mr.sock t >/dev/null
python3 -c "
from PIL import Image; Image.open('/tmp/t.png').resize((640,360)).save('/tmp/ts.png')"
