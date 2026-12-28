exec > /tmp/rt32.txt 2>&1
set -x
U=pou; P=$(pgrep -u $U -x xfce4-session || pgrep -u $U -x plasmashell); echo P=$P
ENV=$(procstat -e $P | tr ' ' '\n' | grep -E '^(DISPLAY|DBUS_SESSION_BUS_ADDRESS|XDG_RUNTIME_DIR|XAUTHORITY|LANG)=' | tr '\n' ' ')
echo "$ENV"
R() { su $U -c "env HOME=/home/$U $ENV $*"; }
uname -m; ls -la /usr/local/bin/llama-server /usr/local/share/pou/ia/ /var/run/pou-iso64/usr/local/share/pou/ia/ 2>&1
kldstat | grep -i "hms\|hkbd\|usbhid\|hidmap"; ls /dev/input; mount | grep pou-iso64; pgrep -fl gnome-keyring; ls /home/pou/.config/plank/dock1/launchers/ 2>&1 | tail -4
# 1. touches / OSD
R /usr/local/bin/pou-touches volume+ ; R /usr/local/bin/pou-touches lum+ ; mixer vol 2>&1 | head -2
R "pgrep -fl pou-touches"
# 2. comptes
R "/usr/local/bin/pou-comptes ajouter google teste.pou@gmail.com Teste"
R "/usr/local/bin/pou-comptes liste"
R "ls /home/pou/.config/evolution/sources/"
UID1=$(R "/usr/local/bin/pou-comptes liste" | python3.12 -c "import json,sys;print(json.load(sys.stdin)[0]['uid'])")
R "/usr/local/bin/pou-comptes supprimer $UID1"; R "/usr/local/bin/pou-comptes liste"
echo segredo | R "/usr/local/bin/pou-comptes ajouter icloud t@icloud.com T" 
R "secret-tool search --all e-source-uid x" ; R "/usr/local/bin/pou-comptes liste"
# 3. enregistrement 4 s avec le son du système
R "python3.12 -c \"
import importlib.machinery,time
m=importlib.machinery.SourceFileLoader('e','/usr/local/bin/pou-enregistreur').load_module()
s=[n for n,d in m.sources_son()]; print('sources',s)
e=m.Enregistrement((0,0,800,600),s[:2],True); e.demarrer(); time.sleep(4); print('ok',e.arreter(),e.fichier)
\""
R "ls -la ~/Vid*/" ; f=$(ls -t /home/pou/Vid*/*.mov | head -1); ffprobe -v error -show_entries stream=codec_name,codec_type,duration "$f"
# 4. IA
R "python3.12 -c \"
import importlib.machinery,time,urllib.request,json
m=importlib.machinery.SourceFileLoader('ia','/usr/local/bin/pou-ia').load_module()
t=time.time(); print('serveur', m.demarrer_serveur(), int(time.time()-t),'s', m.modele())
q=urllib.request.Request('http://127.0.0.1:8765/completion',data=json.dumps({'prompt':'Bonjour','n_predict':1}).encode(),headers={'Content-Type':'application/json'})
print(urllib.request.urlopen(q,timeout=2400).read()[:300])
\""
tail -5 /home/pou/.cache/pou-ia.log
echo FIMT
mkdir -p /media/f; mount -t msdosfs /dev/ada1 /media/f && cp /tmp/rt32.txt /media/f/ && umount /media/f; sync
