exec > /tmp/rh2.txt 2>&1
set -x
P=/tmp/pha; cp /tmp/pou-home-aide $P; chmod +x $P
umount /var/pouhome 2>/dev/null; mdconfig -du md0; rm -f /tmp/h.img /var/db/pou/home-partage /var/db/pou/home-partage-non
truncate -s 300m /tmp/h.img; md=$(mdconfig -f /tmp/h.img)
DOAS_USER=pou $P cloner $md
mount -p | grep -i "pouhome\|nullfs" | grep -v compat
DOAS_USER=gui $P copier
ls -la /var/pouhome; ls -la /var/pouhome/home | grep "A.txt\|B.txt\|G.txt"; cat /var/pouhome/.pouos-home /var/db/pou/home-partage
# ancien format : dossier par compte -> migré vers le dossier commun, sans doublon
$P stopper; mount -t ext2fs /dev/ext2fs/POUHOME /var/pouhome
mv /var/pouhome/home /var/pouhome/pou; mkdir /var/pouhome/gui; echo old > /var/pouhome/gui/OLD.txt
printf 'compte=pou\ncompte=gui\nauto=oui\nformat=pouOS-home-1\n' > /var/pouhome/.pouos-home; umount /var/pouhome
$P demarrer; ls -la /var/pouhome; ls /var/pouhome/home | grep "A.txt\|OLD.txt\|G.txt"
mount -p | grep -i "pouhome\|nullfs" | grep -v compat
# disque retiré physiquement
$P stopper; mdconfig -du $md; $P debrancher; mount -p | grep -c pouhome
echo FIMH
mkdir -p /media/f; mount -t msdosfs /dev/ada1 /media/f && cp /tmp/rh2.txt /media/f/ && umount /media/f; sync
