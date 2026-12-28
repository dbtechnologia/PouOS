#!/bin/sh
# qboot.sh MANAGER(oc|cl) SECONDS : OVMF, gestionnaire sur IDE, image pouOS en clé USB
M=$1; T=$2; rm -f /tmp/qb.qcow2 /tmp/qb.sock; qemu-img create -q -f qcow2 -F raw -b /home/claude/pouiso/pouos-0.1-universal.iso /tmp/qb.qcow2
cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/qbv.fd
timeout $((T+${3:-0}+40)) qemu-system-x86_64 -machine q35 -accel tcg -m 2048 -display none -vga std \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/qbv.fd \
 -drive if=none,id=m,file=/tmp/ocdl/$M.img,format=raw -device ide-hd,drive=m,bus=ide.0,bootindex=0 \
 -drive if=none,id=d,file=/tmp/qb.qcow2,format=qcow2 -device qemu-xhci -device usb-storage,drive=d \
 -device usb-kbd -monitor unix:/tmp/qb.sock,server,nowait >/dev/null 2>&1 &
sleep $T; [ -n "$3" ] && { echo "sendkey ret" | socat - UNIX-CONNECT:/tmp/qb.sock >/dev/null; sleep $3; }; echo "screendump /tmp/qb-$M.ppm" | socat - UNIX-CONNECT:/tmp/qb.sock >/dev/null; sleep 1
python3 -c "from PIL import Image; Image.open('/tmp/qb-$M.ppm').save('/tmp/qb-$M.png')"
echo quit | socat - UNIX-CONNECT:/tmp/qb.sock >/dev/null 2>&1; sleep 1; rm -f /tmp/qb.qcow2
