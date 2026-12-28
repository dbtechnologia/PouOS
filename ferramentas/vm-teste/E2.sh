rd() { n=$(find /usr/share/zoneinfo /usr/lib -type f 2>/dev/null | head -400 | xargs cat 2>/dev/null | wc -c); echo "== $1 leitura=$n bytes; $(dmesg | grep -c 'g_vfs_done.*error') erros vfs"; }
rd inicio
sysctl kern.geom.debugflags=16 >/dev/null
gpart recover nda0; rd recover
gpart add -a 1m -b 24696832 -t freebsd-ufs -l pou-persist nda0; rd add
sleep 2
newfs -U -t -L pou-persist /dev/nda0p3 >/dev/null 2>&1; rd newfs
mkdir -p /persist; mount -o noatime /dev/nda0p3 /persist; rd mount-rw
sysctl kern.geom.debugflags=0 >/dev/null
echo teste-persist > /persist/x; sync; rd escrita
cat /persist/x; mount -p | head -3
