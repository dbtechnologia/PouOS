R=/tmp/l32; X=$(ls /var/run/sddm/xauth_* | head -1); cp $X $R/tmp/xa
chroot $R /bin/sh -c "export HOME=/tmp/h DISPLAY=:0 XAUTHORITY=/tmp/xa; $* > /tmp/h/g32.log 2>&1 &"
