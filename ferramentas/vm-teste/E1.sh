chk() { echo "== $1"; ls /bin | wc -l; dmesg | tail -4; }
sysctl kern.geom.debugflags=16
gpart recover nda0; chk recover
gpart add -a 1m -b 24696832 -t freebsd-ufs -l pou-persist nda0; chk add
sleep 2; ls /dev/gpt /dev/nda0*
newfs -U -t -L pou-persist /dev/nda0p3 >/dev/null 2>&1; chk newfs
