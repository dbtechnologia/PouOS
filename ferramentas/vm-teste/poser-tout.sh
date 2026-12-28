#!/bin/sh
# pose tous les fichiers de la session dans les deux éditions
set -e
export POU_JOURNAL=/home/claude/pouiso/isoedit-journal-1012b.bin
ISO=/home/claude/pouiso/pouos-0.1-universal.iso
T=/home/claude/pou-build/tools/isoedit.py
O=/home/claude/pou-build/overlay
p() { python3 $T $ISO poser $1 "$2" "$3" ${4:-} >/dev/null && echo "posé $1 $2"; }
for ed in amd64 i386; do
  [ $ed = amd64 ] && S=$O/common || S=$O/xfce
  for f in usr/local/bin/pou-ia usr/local/bin/pou-sessao usr/local/bin/pou-touches usr/local/bin/pou-dmg \
           usr/local/bin/pou-comptes usr/local/bin/pou-enregistreur usr/local/libexec/pou-luminosite-aide \
           usr/local/libexec/pou-home-aide; do p $ed /$f $O/common/$f 0755; done
  for f in usr/local/etc/devd/pou-homepartage.conf usr/local/etc/xdg/autostart/pou-touches.desktop \
           usr/local/share/applications/pou-sessao.desktop usr/local/share/applications/pou-dmg.desktop \
           usr/local/share/applications/pou-agenda.desktop usr/local/share/applications/pou-contatos.desktop \
           usr/local/share/applications/pou-enregistreur.desktop; do p $ed /$f $O/common/$f 0644; done
  for a in pou-sessao pou-enregistreur pou-agenda pou-contatos; do p $ed /Applications/$a.desktop $O/common/usr/local/share/applications/$a.desktop 0644; done
  p $ed /usr/local/bin/pou-reglages $S/usr/local/bin/pou-reglages
  p $ed /usr/local/sbin/pou-install $S/usr/local/sbin/pou-install
  p $ed /usr/local/etc/doas.conf $S/usr/local/etc/doas.conf
  p $ed /usr/local/share/applications/mimeinfo.cache /tmp/mimeinfo-$ed.cache
done
p amd64 /usr/local/share/pou/plasma-disposition.js $O/plasma/usr/local/share/pou/plasma-disposition.js 0644
p amd64 /usr/local/bin/pou-session-setup /tmp/pss-amd64.new
X=$O/xfce
p i386 /usr/local/bin/pou-xfce-disposition $X/usr/local/bin/pou-xfce-disposition 0755
p i386 /usr/share/skel/dot.config/plank/dock1/launchers/13-sessao.dockitem $X/usr/share/skel/dot.config/plank/dock1/launchers/13-sessao.dockitem 0644
p i386 /usr/local/etc/rc.d/pou_ia32 $X/usr/local/etc/rc.d/pou_ia32 0755
p i386 /usr/local/etc/rc.d/pou_kld32 /tmp/pou_kld32
p i386 /boot/loader.conf /tmp/loader-i386.conf
p i386 /usr/local/etc/pam.d/lightdm $X/usr/local/etc/pam.d/lightdm 0644
p i386 /usr/local/etc/xdg/autostart/pou-trousseau.desktop $X/usr/local/etc/xdg/autostart/pou-trousseau.desktop 0644
p i386 /usr/local/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml $X/usr/local/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml 0644
p i386 /usr/local/bin/llama-server /home/claude/x386/llama-server.i386 0755
echo FIN
