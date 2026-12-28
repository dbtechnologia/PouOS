#!/bin/sh
# Reaplica overlay/xfce na raiz já construída e refaz a ISO i386 (passos 6-9 do build-linux-i386.sh, sem baixar nada).
set -eu
S=/home/claude/pou-build; W=$S/_build-i386; ROOT=$W/root; LABEL="pouOS_Legere"; ISO=$W/pouos-legere-0.1-i386.iso
copy_overlay() {
  [ -d "$1" ] || return 0
  ( cd "$1" && find . -type f ) | while read -r f; do
    mkdir -p "$(dirname "$ROOT/$f")"
    if [ -x "$1/$f" ]; then mode=0755; else mode=0644; fi
    install -m "$mode" "$1/$f" "$ROOT/$f"
  done
}
# fichiers communs modifiés depuis la construction (sauf etc/rc.conf : l'édition Légère y ajoute lightdm)
( cd "$S/overlay/common" && find . -type f ! -path ./etc/rc.conf ) | while read -r f; do
  mkdir -p "$(dirname "$ROOT/$f")"
  if [ -x "$S/overlay/common/$f" ]; then mode=0755; else mode=0644; fi
  install -m "$mode" "$S/overlay/common/$f" "$ROOT/$f"
done
copy_overlay "$S/overlay/xfce"
# Étiquette propre à l'édition 32 bits (ISO universelle : deux éditions sur le même support) et marque lue par le menu de démarrage
for F in "$ROOT/etc/fstab" "$ROOT/conf/base/etc/fstab"; do
  sed -i 's|^/dev/iso9660/[^ ]*|/dev/iso9660/pouOS_Legere|' "$F"
done
printf 'pouos-legere i386 14.5\n' > "$ROOT/boot/pou-legere"
rm -rf "$ROOT/usr/share/skel/dot.config/xfce4/panel"
gtk-update-icon-cache -q -f -t "$ROOT/usr/local/share/icons/hicolor"
# home Live (e a cópia-base em /conf/base/home) recebem a configuração do skel
for H in "$ROOT/home/pou" "$ROOT/conf/base/home/pou"; do
  mkdir -p "$H/.config"
  rm -rf "$H/.config/xfce4/panel"
  cp -R "$ROOT/usr/share/skel/dot.config/." "$H/.config/"
  chown -R 1001:1001 "$H/.config"
done
python3 "$S/tools/taille.py" "$ROOT" > "$ROOT/usr/local/etc/pou/taille-systeme"
NEW="$ISO.novo"; rm -f "$NEW"
xorriso -as mkisofs -quiet -R -V "$LABEL" -publisher "Projet pouOS" -iso-level 3 \
  -b boot/cdboot -no-emul-boot -o "$NEW" "$ROOT"
POU_SANS_EFI=1 python3 "$S/tools/hybrid.py" "$NEW" "$ROOT/boot/pmbr" "$ROOT/boot/isoboot"
mv "$NEW" "$ISO"
( cd "$W" && sha256sum "$(basename "$ISO")" > "$(basename "$ISO").sha256" )
ls -la "$ISO"; cat "$ISO.sha256"
