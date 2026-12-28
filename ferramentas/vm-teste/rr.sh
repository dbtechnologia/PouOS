# teste manual do reroot
src=$(mount -p | awk '$2=="/" {print $1}'); echo "src=$src"
lab=${src#/dev/}; dev=$(glabel status | awk -v l="$lab" '$1==l {print $3}'); echo "dev=$dev"
t=/tmp/rrtest; mkdir -p $t
mount -t cd9660 -o ro /dev/$dev $t && { ls $t/usr/local/etc/pou/build-id; umount $t; echo MONTAGE-BRUT-OK; }
kenv pou.reroot=1; kenv vfs.root.mountfrom="cd9660:/dev/$dev"; kenv vfs.root.mountfrom.options=ro
sync; reboot -r
