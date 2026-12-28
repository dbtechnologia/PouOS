#!/bin/sh
exec > /tmp/r2.txt 2>&1
set -x
uname -m
ls -l /usr/local/bin/tor /usr/local/bin/tor-browser /usr/local/bin/obfs4proxy /usr/local/bin/snowflake-client /usr/local/bin/pou-webapp /usr/local/bin/torsocks 2>&1
tor --version | head -1
ldd /usr/local/bin/tor | grep -i "not found"
pfctl -sr 2>&1 | head -3; grep anchor /etc/pf.conf
echo "== VPN Tor"
/usr/local/libexec/pou-vpn connecter tor
/usr/local/libexec/pou-vpn etat
id _tor; ifconfig lo1; pfctl -a pou/vpn -sn; pfctl -a pou/vpn -sr
tail -5 /var/log/pou-tor.log
sockstat -4l | grep -E "tor|9040|5353|9050"
timeout 20 drill example.com 2>&1 | tail -4
timeout 20 fetch -o /dev/null https://check.torproject.org/ 2>&1 | tail -2
/usr/local/libexec/pou-vpn ponts snowflake; cat /var/db/pou/vpn/tor/ponts
/usr/local/libexec/pou-vpn deconnecter; /usr/local/libexec/pou-vpn connecter tor >/dev/null; grep -c "^Bridge snowflake" /var/db/pou/vpn/tor/torrc; grep ClientTransport /var/db/pou/vpn/tor/torrc
/usr/local/libexec/pou-vpn deconnecter
/usr/local/libexec/pou-vpn ponts aucun
pfctl -a pou/vpn -sr; ifconfig lo1 2>&1 | head -1; pgrep -l tor
echo "== webapps"
ls -l /usr/local/share/applications/pou-webapp-* /Applications/pou-webapp-* /Applications/tor-browser.desktop
/usr/local/bin/python3.12 -c "import PyQt6.QtWebEngineWidgets as w; print('webengine ok')"
su -m pou -c "env HOME=/home/pou QT_QPA_PLATFORM=offscreen timeout 25 /usr/local/bin/pou-webapp whatsapp"; echo "rc=$?"
su -m pou -c "env HOME=/home/pou QT_QPA_PLATFORM=offscreen timeout 25 /usr/local/bin/pou-webapp claude"; echo "rc=$?"
ls /home/pou/.local/share/pou/webapps/
timeout 30 /usr/local/bin/tor-browser --version 2>&1 | tail -2
echo "== home aide (arreter)"
pw useradd gui -m -G wheel,operator -s /bin/sh -h - 2>/dev/null
su -m gui -c 'doas -n /usr/local/libexec/pou-home-aide etat'
echo "== disques aide apfs/hfs"
grep -c NXSB /usr/local/libexec/pou-disques-aide
echo FIM
mkdir -p /mnt/f; mount -t msdosfs /dev/ada1 /mnt/f && cp /tmp/r2.txt /mnt/f/ && umount /mnt/f; sync
