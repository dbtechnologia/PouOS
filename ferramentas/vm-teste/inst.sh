umount /mnt 2>/dev/null
setsid nohup doas /usr/local/sbin/pou-install --auto /tmp/c.conf > /tmp/inst.out 2>&1 < /dev/null &
