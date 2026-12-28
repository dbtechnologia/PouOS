#!/bin/sh
exec > /tmp/r.txt 2>&1
for m in $(mount -p | awk '$1=="/dev/ada1" || $1=="/dev/ada2" || $1 ~ /ext2fs/ || $1 ~ /msdosfs/ {print $2}'); do umount -f $m; done
U() { su -m gui -c "export HOME=/home/gui USER=gui; cd; $1"; }
set -x
mount | grep -E "media|tmpfs"
pw useradd gui -m -G wheel,operator,video -s /bin/sh -h - 2>&1
U 'doas -n id -u'
echo "== backup FAT32"
mkdir -p /media/SAUVE && mount_msdosfs -u gui -g gui -m 755 /dev/ada1 /media/SAUVE && echo montado
U 'mkdir -p Documents; echo ola > Documents/a.txt; dd if=/dev/random of=Documents/b.bin bs=1m count=20 2>/dev/null; ln -s a.txt Documents/l'
U '/usr/local/bin/pou-sauvegarde disques; /usr/local/bin/pou-sauvegarde configurer /media/SAUVE actif; /usr/local/bin/pou-sauvegarde etat'
U '/usr/local/bin/pou-sauvegarde lancer'
U '/usr/local/bin/pou-sauvegarde liste; /usr/local/bin/pou-sauvegarde etat'
ls -la /media/SAUVE /media/SAUVE/Sauvegardes-pouOS.pousauve; ls /media/SAUVE/Sauvegardes-pouOS.pousauve/bandes | wc -l
U 'echo mudou >> Documents/a.txt; sleep 2; /usr/local/bin/pou-sauvegarde lancer; /usr/local/bin/pou-sauvegarde liste'
R=$(U '/usr/local/bin/pou-sauvegarde racine'); echo "racine=$R"; ls -la "$R"/*/Documents; ls -li "$R"/*/Documents/b.bin; df -h "$R"
U 'rm Documents/a.txt; S=$(/usr/local/bin/pou-sauvegarde liste | tr -d "[]\" " | cut -d, -f1); /usr/local/bin/pou-sauvegarde restaurer $S Documents/a.txt; cat ~/Restauré/a.txt'
U '/usr/local/bin/pou-sauvegarde detacher'; mount | grep -c concat; mdconfig -l
echo "== agrandir"
U 'doas -n /usr/local/libexec/pou-sauvegarde-aide agrandir /media/SAUVE/Sauvegardes-pouOS.pousauve 1'; ls /media/SAUVE/Sauvegardes-pouOS.pousauve/bandes | wc -l
echo "== home partilhado"
U 'doas -n /usr/local/libexec/pou-home-aide etat'
U 'doas -n /usr/local/libexec/pou-home-aide cloner ada2'
U 'doas -n /usr/local/libexec/pou-home-aide etat'
cat /var/pouhome/.pouos-home /var/db/pou/home-partage; ls -la /var/pouhome /var/pouhome/gui/Documents
/usr/local/libexec/pou-home-aide stopper; mount | grep -E "pouhome|ext2"
echo "== simular boot"
service pou_homepartage start; mount | grep -E "pouhome|ext2|nullfs"
U 'echo partilhado > ~/Documents/p.txt'; ls -l /var/pouhome/gui/Documents/p.txt
service pou_homepartage stop; mount | grep -E "pouhome|ext2"; ls /home/gui/Documents
echo "== Live: compte pou mappé"
rm -f /var/db/pou/home-partage; service pou_homepartage start; mount | grep -E "pouhome|nullfs"; ls -la /home/pou | head -5
service pou_homepartage stop
echo "== arreter"
U 'doas -n /usr/local/libexec/pou-home-aide arreter'; /usr/local/libexec/pou-home-aide demarrer; mount | grep -c "on /home/gui"; /usr/local/libexec/pou-home-aide stopper
echo FIM; cp /tmp/r.txt /media/SAUVE/r.txt; sync
