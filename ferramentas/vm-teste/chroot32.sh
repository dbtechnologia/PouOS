#!/bin/sh
# teste da edição 32 bits dentro do Live 64 (o núcleo amd64 executa binários i386) : chroot na partição pouOS_Legere
R=/tmp/l32; mkdir -p $R
mount | grep -q " $R " || mount -t cd9660 -o ro /dev/da0p3 $R 2>/dev/null || mount -t cd9660 -o ro /dev/iso9660/pouOS_Legere $R 2>/dev/null || { ls /dev/iso9660; exit 1; }
mount | grep -q "$R/dev" || { mount -t devfs devfs $R/dev; mount -t tmpfs tmpfs $R/tmp; mkdir -p $R/tmp/.X11-unix; mount -t nullfs /tmp/.X11-unix $R/tmp/.X11-unix
mount -t tmpfs tmpfs $R/var 2>/dev/null; }; mkdir -p $R/var/run $R/var/tmp
chroot $R /bin/sh -c '/sbin/ldconfig -elf /lib /usr/lib /usr/local/lib $(cat /usr/local/libdata/ldconfig/* 2>/dev/null)'
echo "== arquitetura dos binários"; file $R/usr/local/bin/sinusoidale $R/usr/local/bin/python3.12 | cut -c1-110
chroot $R /usr/local/bin/sinusoidale --version
chroot $R /bin/sh -c 'export HOME=/tmp/h QT_QPA_PLATFORM=offscreen; mkdir -p $HOME; cd $HOME
 pixellab --cli modelos 2>&1 | tail -6
 pixellab --cli gerar "flor" --tamanho 192x192 -o /tmp/h/g.png 2>&1 | tail -1; ls -la /tmp/h/g.png
 pixellab --cli remover-fundo /tmp/h/g.png --precisao fast -o /tmp/h/rb.png 2>&1 | tail -1; ls -la /tmp/h/rb.png
 cd /usr/local/share/directeur && python3.12 -c "
import directeur, directeur.plugins as p
from directeur.qt import QtWidgets
print(\"directeur\", directeur.__version__, QtWidgets.__name__)
p.export_paths(); p.load_all(force=True); print(\"plugins\", {k:v for k,v in p.STATUS.items() if k!=\"errors\"})
" 2>&1 | tail -3'
echo FIM32
