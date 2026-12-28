exec > /tmp/rh.txt 2>&1
set -x
P=/tmp/pha; cp /tmp/pou-home-aide $P; chmod +x $P
id pou; ls -la /home
truncate -s 300m /tmp/h.img; md=$(mdconfig -f /tmp/h.img); echo md=$md
echo "fichier A" > /home/pou/A.txt; chown pou /home/pou/A.txt
DOAS_USER=pou $P cloner $md
mount -p | grep -i "pouhome\|nullfs"
ls -la /var/pouhome /var/pouhome/home | head -30; cat /var/pouhome/.pouos-home /var/db/pou/home-partage
DOAS_USER=pou $P etat
# autre édition / autre nom de compte / autre UID
pw useradd gui -u 1077 -m -s /bin/sh; echo "fichier G" > /home/gui/G.txt; chown gui /home/gui/G.txt
DOAS_USER=gui $P copier
ls -la /var/pouhome; ls -la /var/pouhome/home | head -30
# débranchement à chaud puis fichier créé hors disque
$P debrancher; mount -p | grep -i "pouhome\|nullfs"; ls -la /home/pou | head
sleep 2; echo "fichier B hors disque" > /home/pou/B.txt; chown pou /home/pou/B.txt
$P brancher; mount -p | grep -i "pouhome\|nullfs"
ls -la /home/pou | head -30; ls -la /var/pouhome/home | grep -c "A.txt\|B.txt\|G.txt"
DOAS_USER=pou $P etat
# ancien format (un dossier par compte) -> migration
$P stopper; mount -p | grep -c pouhome
echo FIMH
mkdir -p /media/f; mount -t msdosfs /dev/ada1 /media/f && cp /tmp/rh.txt /media/f/ && umount /media/f; sync
