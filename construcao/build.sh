#!/bin/sh
#
# pouOS — construction de l'image ISO Live/installable
#
# À exécuter en root sur un hôte FreeBSD 15 amd64 (l'édition i386 se
# construit aussi depuis un hôte amd64, grâce à la compatibilité 32 bits).
#
#   ./build.sh amd64          -> pouos-<version>-amd64.iso   (UEFI + BIOS)
#   ./build.sh i386           -> pouos-legere-<version>-i386.iso (BIOS)
#
# Variables utiles (surchargables dans l'environnement) :
#   POU_VERSION   version affichée (défaut : 0.1)
#   REL_AMD64     version FreeBSD pour amd64 (défaut : 15.1-RELEASE)
#   REL_I386      version FreeBSD pour i386  (défaut : 14.5-RELEASE)
#   WORKDIR       dossier de travail (défaut : /usr/local/pou-build)
#   MIRROR        miroir FreeBSD (défaut : https://download.freebsd.org)
#
set -eu

ARCH="${1:-amd64}"
POU_VERSION="${POU_VERSION:-0.1}"
REL_AMD64="${REL_AMD64:-15.1-RELEASE}"
REL_I386="${REL_I386:-14.5-RELEASE}"
WORKDIR="${WORKDIR:-/usr/local/pou-build}"
MIRROR="${MIRROR:-https://download.freebsd.org}"
SRCDIR="$(cd "$(dirname "$0")" && pwd)"
LABEL="pouOS 1.0 installer"

log()  { printf '\033[1;34m[pou]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[pou] erreur :\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || die "lancez ce script en root."
[ "$(uname -s)" = FreeBSD ] || die "l'hôte de construction doit être FreeBSD."

case "$ARCH" in
  amd64) REL="$REL_AMD64"; EDITION="pouos";        DESKTOP="plasma" ;;
  i386)  REL="$REL_I386";  EDITION="pouos-legere"; DESKTOP="xfce"   ;;
  *)     die "architecture inconnue : $ARCH (amd64 ou i386)" ;;
esac

ROOT="$WORKDIR/$ARCH/root"
DIST="$WORKDIR/$ARCH/dist"
ISO="$WORKDIR/${EDITION}-${POU_VERSION}-${ARCH}.iso"

cleanup() {
  for m in "$ROOT/dev" "$ROOT/tmp/pou-pkgcache"; do
    mount | grep -q " on $m " && umount -f "$m" || true
  done
}
trap cleanup EXIT INT TERM

# ---------------------------------------------------------------------------
log "1/7  Téléchargement de FreeBSD $REL ($ARCH)"
mkdir -p "$DIST"
for set in base.txz kernel.txz; do
  if [ ! -f "$DIST/$set" ]; then
    fetch -o "$DIST/$set" "$MIRROR/releases/$ARCH/$REL/$set"
  fi
done

# ---------------------------------------------------------------------------
log "2/7  Extraction du système de base"
if [ -d "$ROOT" ]; then
  chflags -R noschg "$ROOT" 2>/dev/null || true
  rm -rf "$ROOT"
fi
mkdir -p "$ROOT"
tar -xpf "$DIST/base.txz"   -C "$ROOT"
tar -xpf "$DIST/kernel.txz" -C "$ROOT"

# ---------------------------------------------------------------------------
log "3/7  Installation des paquets ($DESKTOP)"
cp /etc/resolv.conf "$ROOT/etc/resolv.conf"
mount -t devfs devfs "$ROOT/dev"
mkdir -p "$WORKDIR/pkgcache/$ARCH" "$ROOT/tmp/pou-pkgcache"
mount -t nullfs "$WORKDIR/pkgcache/$ARCH" "$ROOT/tmp/pou-pkgcache"

LISTS="$SRCDIR/packages/common.txt $SRCDIR/packages/$ARCH.txt"
WANTED="$(cat $LISTS | sed -e 's/#.*//' -e '/^[[:space:]]*$/d' | tr '\n' ' ')"

chroot "$ROOT" /bin/sh -c "
  set -e
  export ASSUME_ALWAYS_YES=yes PKG_CACHEDIR=/tmp/pou-pkgcache
  pkg bootstrap -f
  pkg update -f
  AVAILABLE=''
  for p in $WANTED; do
    if [ -n \"\$(pkg rquery '%n' \"\$p\" 2>/dev/null)\" ]; then
      AVAILABLE=\"\$AVAILABLE \$p\"
    else
      echo \"[pou] avertissement : paquet introuvable, ignoré : \$p\" >&2
    fi
  done
  pkg install -y \$AVAILABLE
  pkg clean -y
"

# Applications pouOS : PixelLab, Sinusoïdale, Directeur (installateurs officiels de chaque programme, dans la racine)
mkdir -p "$ROOT/tmp/apps"
cp -R "$SRCDIR/apps/fontes" "$SRCDIR/apps/instalar-apps-freebsd.sh" "$ROOT/tmp/apps/"
chroot "$ROOT" /bin/sh -c "export ASSUME_ALWAYS_YES=yes PKG_CACHEDIR=/tmp/pou-pkgcache; sh /tmp/apps/instalar-apps-freebsd.sh" \
  || echo "[pou] avertissement : installation des applications pouOS incomplète" >&2
rm -rf "$ROOT/tmp/apps"

umount "$ROOT/tmp/pou-pkgcache"
rmdir "$ROOT/tmp/pou-pkgcache"

# ---------------------------------------------------------------------------
log "4/7  Application de l'overlay pouOS"
copy_overlay() {
  [ -d "$1" ] || return 0
  ( cd "$1" && find . -type f ) | while read -r f; do
    mkdir -p "$(dirname "$ROOT/$f")"
    # Conserve le bit d'exécution des scripts de l'overlay
    if [ -x "$1/$f" ]; then mode=0755; else mode=0644; fi
    install -m "$mode" "$1/$f" "$ROOT/$f"
  done
}
copy_overlay "$SRCDIR/overlay/common"
copy_overlay "$SRCDIR/overlay/$DESKTOP"
# Exécutables
chmod 0755 "$ROOT"/usr/local/bin/pou-* "$ROOT"/usr/local/sbin/pou-* \
           "$ROOT"/usr/local/etc/rc.d/pou_*
chmod 0600 "$ROOT/usr/local/etc/doas.conf"

# Version et identité
cat > "$ROOT/usr/local/etc/pou-release" <<EOF
NAME="pouOS"
EDITION="$EDITION"
VERSION="$POU_VERSION"
ARCH="$ARCH"
FREEBSD="$REL"
EOF
# Démarrage automatique allégé (PC anciens) : ces services ne démarrent
# plus d'office ; pou-session-setup les lance quand ils servent.
mkdir -p "$ROOT/usr/local/share/pou/autostart-optionnel"
for a in baloo_file geoclue-demo-agent org.fcitx.Fcitx5 vboxclient; do
  f="$ROOT/usr/local/etc/xdg/autostart/$a.desktop"
  [ -f "$f" ] && mv "$f" "$ROOT/usr/local/share/pou/autostart-optionnel/"
done
mkdir -p "$ROOT/usr/local/etc/pou"
echo "$DESKTOP" > "$ROOT/usr/local/etc/pou/desktop"

# Classes de langue (login.conf)
cat "$SRCDIR/overlay/login.conf.pou" >> "$ROOT/etc/login.conf"
chroot "$ROOT" cap_mkdb /etc/login.conf

# Utilisateur Live (sans mot de passe, connexion automatique)
chroot "$ROOT" pw useradd pou -m -c "pouOS Live" -G wheel,video,operator \
  -s /bin/sh -L pou_fr -w none
chroot "$ROOT" su -l pou -c "xdg-user-dirs-update" 2>/dev/null || true
# Raccourci « Installer pouOS » sur le bureau Live
mkdir -p "$ROOT/home/pou/Desktop"
cat > "$ROOT/home/pou/Desktop/installer-pou.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Installer pouOS
Name[pt_BR]=Instalar o pouOS
Exec=doas /usr/local/sbin/pou-install
Terminal=true
Icon=system-software-install
EOF
chmod 0755 "$ROOT/home/pou/Desktop/installer-pou.desktop"
chroot "$ROOT" chown -R pou:pou /home/pou

# Gestionnaire de session selon le bureau
if [ "$DESKTOP" = plasma ]; then
  chroot "$ROOT" sysrc -f /etc/rc.conf sddm_enable=YES
else
  chroot "$ROOT" sysrc -f /etc/rc.conf lightdm_enable=YES
fi

# ---------------------------------------------------------------------------
log "5/7  Préparation du mode Live (racine en lecture seule)"
# /etc et /var sont recopiés en mémoire au démarrage par /etc/rc.initdiskless
echo "/dev/iso9660/$(printf '%s' "$LABEL" | sed 's/ /%20/g') / cd9660 ro 0 0" > "$ROOT/etc/fstab"
echo "tmpfs /tmp tmpfs rw,mode=1777 0 0" >> "$ROOT/etc/fstab"
# Bannière de connexion : « pouOS/amd64 (machine) » au lieu de FreeBSD
sed -i.orig -e 's|%s/%m (%h)|pouOS/%m (%h)|' "$ROOT/etc/gettytab" && rm -f "$ROOT/etc/gettytab.orig"
touch "$ROOT/etc/diskless"
# Points de montage de la couche Linux (la racine Live est en lecture seule)
mkdir -p "$ROOT/compat/linux/dev/fd" "$ROOT/compat/linux/dev/shm" "$ROOT/compat/linux/proc" \
         "$ROOT/compat/linux/sys" "$ROOT/compat/linux/tmp" "$ROOT/compat/linux/home"
mkdir -p "$ROOT/conf/base/etc" "$ROOT/conf/base/var"
tar -cf - -C "$ROOT/etc" . | tar -xpf - -C "$ROOT/conf/base/etc"
tar -cf - -C "$ROOT/var" . | tar -xpf - -C "$ROOT/conf/base/var"
# Taille des disques mémoire (en secteurs de 512 octets)
echo 204800 > "$ROOT/conf/base/etc/md_size"
echo 1048576 > "$ROOT/conf/base/var/md_size"
# Le dossier personnel de l'utilisateur Live doit aussi être inscriptible
mkdir -p "$ROOT/conf/base/home"
tar -cf - -C "$ROOT/home" . | tar -xpf - -C "$ROOT/conf/base/home"
echo 1048576 > "$ROOT/conf/base/home/md_size"
rm -f "$ROOT/etc/resolv.conf" "$ROOT/conf/base/etc/resolv.conf"
umount "$ROOT/dev"

# ---------------------------------------------------------------------------
log "6/7  Image de démarrage EFI"
ESPIMG="$WORKDIR/$ARCH/efiboot.img"
rm -f "$ESPIMG"
if [ "$ARCH" = amd64 ]; then
  ESPSTAGE="$WORKDIR/$ARCH/esp"
  rm -rf "$ESPSTAGE"
  mkdir -p "$ESPSTAGE/EFI/BOOT"
  cp "$ROOT/boot/loader.efi" "$ESPSTAGE/EFI/BOOT/BOOTX64.EFI"
  makefs -t msdos -o fat_type=12 -o sectors_per_track=63 \
         -o volume_label=EFISYS -s 4096k "$ESPIMG" "$ESPSTAGE"
fi

# ---------------------------------------------------------------------------
log "7/7  Création de l'ISO hybride"
rm -f "$ISO"
if [ "$ARCH" = amd64 ]; then
  makefs -t cd9660 -o rockridge -o label="$LABEL" -o publisher="Projet pouOS" \
    -o bootimage="i386;$ROOT/boot/cdboot" -o no-emul-boot \
    -o bootimage="i386;$ESPIMG" -o no-emul-boot -o platformid=efi \
    "$ISO" "$ROOT"
else
  makefs -t cd9660 -o rockridge -o label="$LABEL" -o publisher="Projet pouOS" \
    -o bootimage="i386;$ROOT/boot/cdboot" -o no-emul-boot \
    "$ISO" "$ROOT"
fi

# Table GPT + code de démarrage dans la zone système de l'ISO :
# le même fichier démarre gravé sur DVD ou copié sur clé USB / carte SD.
ESPPARAM=""
for entry in $(etdump --format shell "$ISO"); do
  eval "$entry"
  if [ "${et_platform:-}" = efi ]; then
    espstart=$((et_lba * 2048))
    espsize=$((et_sectors * 512))
    ESPPARAM="-p efi::$espsize:$espstart"
    break
  fi
done
HYBRID="$(mktemp /tmp/pou-hybrid.XXXXXX)"
# shellcheck disable=SC2086
mkimg -s gpt --capacity "$(stat -f %z "$ISO")" \
  -b "$ROOT/boot/pmbr" \
  -p freebsd-boot:="$ROOT/boot/isoboot" \
  $ESPPARAM \
  -o "$HYBRID"
dd if="$HYBRID" of="$ISO" bs=32k count=1 conv=notrunc status=none
rm -f "$HYBRID"

sha256 -q "$ISO" > "$ISO.sha256"
log "Terminé : $ISO ($(du -h "$ISO" | cut -f1))"
log "Écrire sur une clé : dd if=$ISO of=/dev/daX bs=1m conv=sync"
