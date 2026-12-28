#!/bin/sh
# qseq.sh MANAGER T0 : menu après T0 s, Entrée, captures à +4 +10 +18 +30 +45
M=$1; T=$2; rm -f /tmp/qb.qcow2 /tmp/qs-*; qemu-img create -q -f qcow2 -F raw -b /home/claude/pouiso/pouos-0.1-universal.iso /tmp/qb.qcow2
cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/qbv.fd
timeout $((T+150)) qemu-system-x86_64 -machine q35 -accel tcg -m 2048 -display none -vga std \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=/tmp/qbv.fd \
 -drive if=none,id=m,file=/tmp/ocdl/$M.img,format=raw -device ide-hd,drive=m,bus=ide.0,bootindex=0 \
 -drive if=none,id=d,file=${DISK:-/tmp/qb.qcow2},format=${FMT:-qcow2} -device qemu-xhci -device usb-storage,drive=d \
 -device usb-kbd -monitor unix:/tmp/qb.sock,server,nowait >/dev/null 2>&1 &
sleep $T; echo "screendump /tmp/qs-0.ppm" | socat - UNIX-CONNECT:/tmp/qb.sock >/dev/null; [ -n "$4" ] && { echo "sendkey $4" | socat - UNIX-CONNECT:/tmp/qb.sock >/dev/null; sleep 1; }; echo "sendkey ${3:-ret}" | socat - UNIX-CONNECT:/tmp/qb.sock >/dev/null
p=0; for t in ${TS:-4 10 18 30 45}; do sleep $((t-p)); p=$t; echo "screendump /tmp/qs-$t.ppm" | socat - UNIX-CONNECT:/tmp/qb.sock >/dev/null; done
sleep 1; echo quit | socat - UNIX-CONNECT:/tmp/qb.sock >/dev/null 2>&1; sleep 1; rm -f /tmp/qb.qcow2
python3 -c "
from PIL import Image; import glob
for f in sorted(glob.glob('/tmp/qs-*.ppm')):
    im=Image.open(f); im.thumbnail((960,600)); im.save(f[:-4]+'.png'); print(f, 'black' if max(e[1] for e in Image.open(f).getextrema())<10 else 'content')"
