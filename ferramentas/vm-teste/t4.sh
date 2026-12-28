exec > /tmp/r4.txt 2>&1
for m in $(mount -p | awk '$1=="/dev/ada1" || $1=="/dev/ada2" {print $2}'); do umount -f $m; done
U() { su -m gui -c "export HOME=/home/gui USER=gui; cd; $1"; }
set -x
uname -m; freebsd-version; ls -l /usr/local/libexec/pou-utilisateurs
pw useradd gui -m -G wheel,operator,video -s /bin/sh -h -
U 'doas -n id -u'
echo "== Tor i386"
/usr/local/libexec/pou-vpn connecter tor; /usr/local/libexec/pou-vpn etat
ps -o user,command -p "$(cat /var/run/pou-vpn/tor.pid)"; pfctl -a pou/vpn -sn | head -2; sockstat -4l | grep -c _tor
tail -2 /var/log/pou-tor.log
/usr/local/libexec/pou-vpn deconnecter; pgrep -x tor; pfctl -a pou/vpn -sr | wc -l
echo "== webapp i386"
ls -l /usr/local/bin/epiphany /usr/local/bin/pou-webapp; /usr/local/bin/python3.12 -c "import PyQt6.QtWebEngineWidgets" 2>&1 | tail -1
echo "== backup i386 (pacote criado no 64 bits)"
mkdir -p /media/SAUVE && mount_msdosfs -u gui -g gui -m 755 /dev/ada1 /media/SAUVE
U 'mkdir -p Documents; echo i386 > Documents/x.txt; /usr/local/bin/pou-sauvegarde configurer /media/SAUVE actif; /usr/local/bin/pou-sauvegarde etat; /usr/local/bin/pou-sauvegarde lancer; /usr/local/bin/pou-sauvegarde liste'
R=$(U '/usr/local/bin/pou-sauvegarde racine'); ls "$R"; ls "$R"/*/Documents 2>&1 | tail -3; U '/usr/local/bin/pou-sauvegarde detacher'
echo "== home i386"
U 'doas -n /usr/local/libexec/pou-home-aide cloner ada2'
U 'doas -n /usr/local/libexec/pou-home-aide etat'
/usr/local/libexec/pou-home-aide stopper; service pou_homepartage start; mount | grep -E "pouhome|nullfs"
U 'doas -n /usr/local/libexec/pou-home-aide arreter'; service pou_homepartage stop; service pou_homepartage start; mount | grep -c "on /home/gui"; service pou_homepartage stop
echo "== sessao"; pgrep -lx xfce4-session; ls -l /usr/local/bin/xfce4-session-logout /usr/local/bin/dm-tool /usr/local/bin/xflock4
echo FIM
cp /tmp/r4.txt /media/SAUVE/r4.txt; sync
