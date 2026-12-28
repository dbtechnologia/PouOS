sleep 1500
exec > /tmp/rd2.txt 2>&1
set -x
ps axww | grep -i "dispos\|gsettings\|xfconf\|plank\|xfdesktop\|session-setup\|keyring\|evolution\|goa\|pou-" | grep -v grep | cut -c1-150
ls -la /home/pou/.config/pou/
S=$(pgrep -x xfce4-session); E=$(procstat -e $S | tr ' ' '\n' | grep -E '^(DISPLAY|DBUS_SESSION_BUS_ADDRESS|XAUTHORITY)=' | tr '\n' ' ')
su pou -c "env $E gsettings get net.launchpad.plank.dock.settings:/net/launchpad/plank/docks/dock1/ dock-items"
su pou -c "env $E xfconf-query -c xfce4-desktop -l -v" | head -20
su pou -c "env $E xrandr --current" | head -5
tail -60 /home/pou/.xsession-errors
ls /home/pou/.config/plank/dock1/launchers/
mkdir -p /media/f2; mount -t msdosfs /dev/ada1 /media/f2 && cp /tmp/rd2.txt /media/f2/ && umount /media/f2
