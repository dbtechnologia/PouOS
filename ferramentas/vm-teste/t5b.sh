exec > /tmp/r5.txt 2>&1
set -x
cp /tmp/conf.txt /tmp/c.conf
sh /tmp/pi-test386.sh --auto /tmp/c.conf | tail -5
echo "rc=$?"
tail -30 /tmp/pou-install.log
gpart show ada0; gpart show -l ada0; gpart show -p ada0 | head -3
fdisk -s ada0 2>&1 | head; dd if=/dev/ada0 bs=512 count=1 2>/dev/null | od -A d -t x1 | sed -n '28,33p'
mkdir -p /tmp/e; mount -t msdosfs /dev/ada0p1 /tmp/e && find /tmp/e -maxdepth 4 | head -40; umount /tmp/e
mount /dev/ada0p4 /mnt && cat /mnt/etc/fstab /mnt/etc/pou-installe /mnt/boot/loader.conf.d/*.conf; umount /mnt
echo FIM
mkdir -p /media/f; mount -t msdosfs /dev/ada1 /media/f && cp /tmp/r5.txt /tmp/pou-install.log /media/f/ && umount /media/f; sync
