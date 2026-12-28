exec > /tmp/rd4.txt 2>&1
set -x
for b in alacenc dmg2img lv2file hmount usbmuxd darling-dmg xapsd quesa; do ls -la /usr/local/bin/$b /usr/local/sbin/$b 2>/dev/null; done
alacenc 2>&1 | head -2; dmg2img 2>&1 | head -2; lv2file --help 2>&1 | head -2; usbmuxd --version 2>&1 | head -1; ls /usr/local/lib/libquesa* ; asmctl 2>&1 | head -1
U=pou; P=$(pgrep -u $U -x xfce4-session)
ENV=$(procstat -e $P | tr ' ' '\n' | grep -E '^(DISPLAY|DBUS_SESSION_BUS_ADDRESS|XDG_RUNTIME_DIR|XAUTHORITY|LANG)=' | tr '\n' ' ')
R() { su $U -c "env HOME=/home/$U $ENV $*"; }
R "python3.12 -c \"
import importlib.machinery,time
m=importlib.machinery.SourceFileLoader('e','/usr/local/bin/pou-enregistreur').load_module()
s=[n for n,d in m.sources_son()]; print('sources',s)
e=m.Enregistrement((0,0,800,600),s,True); e.demarrer(); time.sleep(60); print('ok',e.arreter(),e.fichier)
\""
f=$(ls -t /home/pou/Vid*/*.mov | head -1); ffprobe -v error -show_entries stream=codec_name,codec_type,duration "$f"
R "/usr/local/bin/pou-touches volume+"; R "/usr/local/bin/pou-touches lum+"
R "pgrep -fl 'pou-touches|gnome-keyring|plank'"
R "gsettings get net.launchpad.plank.dock.settings:/net/launchpad/plank/docks/dock1/ dock-items"
ls /home/pou/.config/plank/dock1/launchers/
R "/usr/local/bin/pou-session" 2>&1 | head -3
mkdir -p /media/f2; mount -t msdosfs /dev/ada1 /media/f2 && cp /tmp/rd4.txt /media/f2/ && umount /media/f2
