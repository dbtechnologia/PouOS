exec > /tmp/rh3.txt 2>&1
set -x
P=/tmp/pha; cp /tmp/pou-home-aide $P; chmod +x $P
$P stopper; mdconfig -du md0 2>/dev/null; rm -f /tmp/h.img /var/db/pou/home-partage
truncate -s 300m /tmp/h.img; md=$(mdconfig -f /tmp/h.img)
DOAS_USER=pou $P cloner $md
DOAS_USER=gui $P copier
mount -p | grep nullfs | grep -v compat
$P stopper; $P demarrer; mount -p | grep nullfs | grep -v compat
DOAS_USER=gui $P arreter; $P stopper; $P demarrer; mount -p | grep nullfs | grep -v compat
$P stopper; mdconfig -du $md
echo FIMH
mkdir -p /media/f; mount -t msdosfs /dev/ada1 /media/f && cp /tmp/rh3.txt /media/f/ && umount /media/f; sync
