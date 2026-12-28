exec > /tmp/rd.txt 2>&1
set -x
ps ax | grep -i "disposition\|session-setup\|pou-xfce" | grep -v grep
ls -la /home/pou/.config/pou/ /home/pou/.config/plank/dock1/launchers/
su pou -c "env DISPLAY=:0 DBUS_SESSION_BUS_ADDRESS=$(procstat -e $(pgrep -x xfce4-session) | tr ' ' '\n' | grep ^DBUS_SESSION | cut -d= -f2-) gsettings get net.launchpad.plank.dock.settings:/net/launchpad/plank/docks/dock1/ dock-items"
cat /home/pou/.xsession-errors | tail -30
kldstat | grep -i "hms\|hkbd\|usbhid\|hidmap\|hmt"
mount | grep pou-iso64
mkdir -p /media/f2; mount -t msdosfs /dev/ada1 /media/f2 && cp /tmp/rd.txt /media/f2/ && umount /media/f2
