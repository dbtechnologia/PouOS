exec > /tmp/rd3.txt 2>&1
set -x
mount -p | grep -i "iso\|cd9660"
ls -la /var/run/.pou-iso64/usr/local/share/pou/ia/ /usr/local/bin/llama-server
/usr/local/bin/llama-server --version
cd /tmp; HOME=/tmp python3.12 -c "
import importlib.machinery,time,urllib.request,json
m=importlib.machinery.SourceFileLoader('ia','/usr/local/bin/pou-ia').load_module()
t=time.time(); print('serveur', m.demarrer_serveur(), int(time.time()-t),'s', m.modele())
q=urllib.request.Request('http://127.0.0.1:8765/completion',data=json.dumps({'prompt':'Bonjour','n_predict':1}).encode(),headers={'Content-Type':'application/json'})
print(urllib.request.urlopen(q,timeout=3000).read()[:200])
"
tail -8 /tmp/.cache/pou-ia.log
kldstat | grep -i "hms\|hkbd\|usbhid\|hidmap"
mkdir -p /media/f2; mount -t msdosfs /dev/ada1 /media/f2 && cp /tmp/rd3.txt /media/f2/ && umount /media/f2
