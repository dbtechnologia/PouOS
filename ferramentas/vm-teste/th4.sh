exec > /tmp/rh4.txt 2>&1
( timeout 15 cat /var/run/devd.seqpacket.pipe 2>/dev/null || timeout 15 cat /var/run/devd.pipe ) > /tmp/ev.txt &
sleep 1; md=$(mdconfig -f /tmp/h.img); sleep 2; mdconfig -du $md; sleep 13
grep -a POUHOME /tmp/ev.txt
echo FIMH
mkdir -p /media/f; mount -t msdosfs /dev/ada1 /media/f && cp /tmp/rh4.txt /media/f/ && umount /media/f; sync
