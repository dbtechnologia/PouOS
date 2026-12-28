exec > /tmp/r6.txt 2>&1
set -x
sysctl hw.model hw.physmem hw.ncpu; grep -o 'Features2=[^ ]*' /var/run/dmesg.boot | head -1
ls -l /usr/local/bin/llama-server /usr/local/share/pou/ia/modele.gguf; file /usr/local/bin/llama-server; head -c 300 /usr/local/bin/llama-server | strings | head
ldd /usr/local/bin/llama-server 2>&1 | grep -i "not found"
llama-server --version 2>&1 | tail -3
su -m pou -c 'llama-server -m /usr/local/share/pou/ia/modele.gguf --host 127.0.0.1 --port 8099 -c 4096 -t 2' > /tmp/ll.txt 2>&1 &
sleep 150
fetch -qo - http://127.0.0.1:8099/health; echo
tail -25 /tmp/ll.txt
pkill -f llama-server
echo FIM6
mount -t msdosfs /dev/ada1 /mnt && cp /tmp/r6.txt /mnt/ && umount /mnt; sync
