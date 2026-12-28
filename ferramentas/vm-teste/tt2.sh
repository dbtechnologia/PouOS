exec > /tmp/rt2.txt 2>&1
U=pou; P=$(pgrep -u $U -x plasmashell || pgrep -u $U -x xfce4-session)
ENV=$(procstat -e $P | tr ' ' '\n' | grep -E '^(DISPLAY|DBUS_SESSION_BUS_ADDRESS|XDG_RUNTIME_DIR|XAUTHORITY|LANG)=' | tr '\n' ' ')
R() { su $U -c "env HOME=/home/$U $ENV $*"; }
R "python3.12 -c \"
import importlib.machinery,time
m=importlib.machinery.SourceFileLoader('e','/usr/local/bin/pou-enregistreur').load_module()
s=[n for n,d in m.sources_son()]; print('sources',s)
e=m.Enregistrement((0,0,1920,1080),s,True); e.demarrer(); time.sleep(40); print('ok',e.arreter(),e.fichier)
\""
f=$(ls -t /home/pou/Vid*/*.mov | head -1); ffprobe -v error -show_entries stream=codec_name,codec_type,duration,width,height "$f"
R "pactl list short modules | grep -c pou_enregistrement"
R "/usr/local/bin/pou-sessao --help" 2>&1 | head -5
echo FIMT
mkdir -p /media/f; mount -t msdosfs /dev/ada1 /media/f && cp /tmp/rt2.txt /media/f/ && umount /media/f; sync
