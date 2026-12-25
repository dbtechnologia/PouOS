#!/bin/sh
#
# pouOS — construction de l'ISO depuis un hôte Linux (Debian/Ubuntu), sans
# machine FreeBSD. Équivalent de build.sh, édition amd64 uniquement.
#
#   sudo ./build-linux.sh
#
# Dépendances : xorriso libarchive-tools gdisk dosfstools mtools curl
#               python3 python3-pip (zstandard, pyelftools)
#               libglib2.0-bin shared-mime-info xfonts-utils desktop-file-utils
#               libgtk-3-bin
#
# Important : la version de base (REL) doit être au moins celle sur laquelle
# les paquets du dépôt ont été compilés (aujourd'hui 15.1), sinon les
# bibliothèques refusent de se charger (« version FBSD_1.x not found »).
#
# Ce que fait ce script et que pkg(8) ferait sur FreeBSD :
#   - résolution des dépendances à partir de packagesite.yaml
#   - extraction des paquets, fichiers « sample », utilisateurs et groupes
#   - caches portables (schémas GLib, MIME, polices X, icônes, .desktop)
#   - linker.hints de /boot/modules (kldxref.py)
# Les bases pwd.db et login.conf.db sont créées au démarrage (rc.d/pou_dbs).
#
set -eu

SRCDIR="$(cd "$(dirname "$0")" && pwd)"
POU_VERSION="${POU_VERSION:-0.1}"
REL="${REL:-15.1-RELEASE}"
ABI="FreeBSD:15:amd64"
BRANCHE="${BRANCHE:-quarterly}"
WORKDIR="${WORKDIR:-$SRCDIR/_build}"
LABEL="pouOS 1.0 installer"
ISO="$WORKDIR/pouos-${POU_VERSION}-amd64.iso"
ROOT="$WORKDIR/root"
TOOLS="$SRCDIR/tools"

log() { printf '\033[1;34m[pou]\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m[pou] erreur :\033[0m %s\n' "$*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || die "lancez ce script en root (sudo)."
for c in bsdtar xorriso mkfs.fat mmd mcopy curl python3 glib-compile-schemas update-mime-database mkfontscale mkfontdir; do
  command -v "$c" >/dev/null 2>&1 || die "commande manquante : $c"
done
# Les paquets FreeBSD sont compressés en zstd : libarchive >= 3.3.3 nécessaire
bsdtar --version | grep -q zstd || die "bsdtar sans zstd ($(bsdtar --version)) : installez un libarchive récent."
python3 -c "import zstandard, elftools" 2>/dev/null || die "modules Python manquants : pip install zstandard pyelftools"

mkdir -p "$WORKDIR/dist" "$WORKDIR/pkgs" "$WORKDIR/manifests"
cd "$WORKDIR"

# ---------------------------------------------------------------------------
log "1/9  Téléchargement de FreeBSD $REL"
for s in base kernel lib32; do
  [ -s "dist/$s.txz" ] || curl -sSf -o "dist/$s.txz" \
    "https://download.freebsd.org/releases/amd64/$REL/$s.txz"
done
curl -sSf -o dist/packagesite.pkg "https://pkg.freebsd.org/$ABI/$BRANCHE/packagesite.pkg"
rm -rf dist/site && mkdir dist/site && bsdtar -xf dist/packagesite.pkg -C dist/site
for f in UIDs GIDs; do
  [ -s "dist/$f" ] || curl -sSf -o "dist/$f" "https://raw.githubusercontent.com/freebsd/freebsd-ports/main/$f"
done

# ---------------------------------------------------------------------------
log "2/9  Résolution et téléchargement des paquets"
python3 "$TOOLS/resolve.py" dist/site/packagesite.yaml \
  "$SRCDIR/packages/common.txt" "$SRCDIR/packages/amd64.txt" > plan.json
python3 - <<EOF
import json
d = json.load(open("plan.json"))
print(f"[pou] {d['count']} paquets, {d['pkgsize_mb']} Mo à télécharger")
for m in d["missing"]: print("[pou] avertissement : paquet introuvable :", m)
EOF
python3 "$TOOLS/download.py" plan.json "https://pkg.freebsd.org/$ABI/$BRANCHE/" pkgs

# ---------------------------------------------------------------------------
log "3/9  Extraction du système de base et des paquets"
if [ -d "$ROOT" ]; then
  chattr -R -i "$ROOT" 2>/dev/null || chflags -R noschg "$ROOT" 2>/dev/null || true
fi
rm -rf "$ROOT" && mkdir -p "$ROOT"
for s in base kernel lib32; do
  bsdtar --numeric-owner --no-fflags -xpf "dist/$s.txz" -C "$ROOT" 2>/dev/null
done
python3 - <<'EOF' > pkglist.txt
import json
for p in json.load(open("plan.json"))["packages"]: print(p["name"])
EOF
while read -r n; do
  bsdtar --numeric-owner --no-fflags -xpf "pkgs/$n.pkg" -C "$ROOT" --exclude '+*' 2>/dev/null
  bsdtar -xOf "pkgs/$n.pkg" +MANIFEST > "manifests/$n.json" 2>/dev/null
done < pkglist.txt

# ---------------------------------------------------------------------------
log "4/9  Ce que pkg ferait à l'installation"
python3 "$TOOLS/postinstall.py" "$ROOT" manifests dist/UIDs dist/GIDs
python3 "$TOOLS/owners.py" "$ROOT" dist/UIDs dist/GIDs dist/base.txz dist/kernel.txz dist/lib32.txz pkgs/*.pkg
# Aplicativos nativos : PixelLab, Directeur (Python/Qt5) et Sinusoïdale (C++, compilé pour FreeBSD amd64)
sh "$SRCDIR/apps/construir-apps.sh" "$ROOT" "$WORKDIR"
glib-compile-schemas "$ROOT/usr/local/share/glib-2.0/schemas"
update-mime-database "$ROOT/usr/local/share/mime" >/dev/null
update-desktop-database "$ROOT/usr/local/share/applications" 2>/dev/null || true
for d in "$ROOT"/usr/local/share/fonts/*/; do
  mkfontscale "$d" 2>/dev/null || true
  mkfontdir "$d" 2>/dev/null || true
done
for t in "$ROOT"/usr/local/share/icons/*/; do
  [ -f "$t/index.theme" ] && gtk-update-icon-cache -q -f -t "$t" 2>/dev/null || true
done
python3 "$TOOLS/kldxref.py" "$ROOT/boot/modules"
# Les paquets ne servent plus (espace disque) : manifestes et propriétaires sont déjà traités
rm -f pkgs/*.pkg

# ---------------------------------------------------------------------------
log "5/9  Allègement (outils de développement inutiles en Live)"
sh "$TOOLS/prune.sh" "$ROOT"

# ---------------------------------------------------------------------------
log "6/9  Overlay pouOS, police Inter, utilisateur Live"
copy_overlay() {
  [ -d "$1" ] || return 0
  ( cd "$1" && find . -type f ) | while read -r f; do
    mkdir -p "$(dirname "$ROOT/$f")"
    # Conserve le bit d'exécution des scripts de l'overlay
    if [ -x "$1/$f" ]; then mode=0755; else mode=0644; fi
    install -m "$mode" "$1/$f" "$ROOT/$f"
  done
}
# Le vrai systemsettings KDE est mis de côté ; « systemsettings » (overlay) ouvre le panneau unique Réglages pouOS
if [ -x "$ROOT/usr/local/bin/systemsettings" ] && [ ! -e "$ROOT/usr/local/libexec/systemsettings-reel" ]; then
  mv "$ROOT/usr/local/bin/systemsettings" "$ROOT/usr/local/libexec/systemsettings-reel"
fi
copy_overlay "$SRCDIR/overlay/common"
copy_overlay "$SRCDIR/overlay/plasma"

# Assistant IA local hors ligne : modèle GGUF (POU_IA_MODELE, ex. Qwen2.5-1.5B-Instruct Q4_K_M, Apache 2.0)
if [ -f "${POU_IA_MODELE:-}" ]; then
  mkdir -p "$ROOT/usr/local/share/pou/ia"
  cp "$POU_IA_MODELE" "$ROOT/usr/local/share/pou/ia/modele.gguf"
fi

# Environnement Linux (Debian) livré dans l'ISO : applications Linux hors ligne (tools/debian-chroot.sh)
if [ -d "${DEBIAN_CHROOT:-}" ]; then
  mkdir -p "$ROOT/compat/debian"
  tar -C "$DEBIAN_CHROOT" -cf - . | tar -C "$ROOT/compat/debian" -xpf -
fi
chmod 0755 "$ROOT"/usr/local/bin/pou-* "$ROOT"/usr/local/sbin/pou-* "$ROOT"/usr/local/etc/rc.d/pou_*
chmod 0600 "$ROOT/usr/local/etc/doas.conf" "$ROOT/etc/wpa_supplicant.conf"
chmod 0755 "$ROOT"/usr/local/libexec/pou-*
# Démarrage automatique allégé (PC anciens) : ces services ne démarrent
# plus d'office ; pou-session-setup les lance quand ils servent.
mkdir -p "$ROOT/usr/local/share/pou/autostart-optionnel"
for a in baloo_file geoclue-demo-agent org.fcitx.Fcitx5 vboxclient networkmgr; do
  f="$ROOT/usr/local/etc/xdg/autostart/$a.desktop"
  [ -f "$f" ] && mv "$f" "$ROOT/usr/local/share/pou/autostart-optionnel/"
done
mkdir -p "$ROOT/usr/local/etc/pou"
echo plasma > "$ROOT/usr/local/etc/pou/desktop"
cat > "$ROOT/usr/local/etc/pou-release" <<EOF
NAME="pouOS"
EDITION="pou"
VERSION="$POU_VERSION"
ARCH="amd64"
FREEBSD="$REL"
EOF
cat "$SRCDIR/overlay/login.conf.pou" >> "$ROOT/etc/login.conf"
echo 'sddm_enable="YES"' >> "$ROOT/etc/rc.conf"

# Police Inter (SIL OFL), non empaquetée par FreeBSD
if [ ! -s dist/Inter.zip ]; then
  curl -sSfL -o dist/Inter.zip https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip || true
fi
if [ -s dist/Inter.zip ]; then
  mkdir -p "$ROOT/usr/local/share/fonts/Inter"
  bsdtar -xf dist/Inter.zip -C "$ROOT/usr/local/share/fonts/Inter" --strip-components 1 \
    'extras/ttf/Inter-*.ttf' 2>/dev/null || bsdtar -xf dist/Inter.zip -C "$ROOT/usr/local/share/fonts/Inter" '*.ttf'
fi

# Utilisateur Live « pou » (uid 1001, sans mot de passe)
python3 "$TOOLS/adduser.py" "$ROOT" pou 1001 "pouOS Live" pou_fr wheel,video,operator
mkdir -p "$ROOT/home/pou/Desktop"
for f in "$ROOT"/usr/share/skel/dot.*; do
  cp -R "$f" "$ROOT/home/pou/.${f##*/dot.}"
done
cp "$ROOT/usr/local/share/applications/pouos-installer.desktop" "$ROOT/home/pou/Desktop/"
chmod 0755 "$ROOT/home/pou/Desktop/pouos-installer.desktop"
# Live : pas de mot de passe, donc pas de verrouillage d'écran (impossible
# à déverrouiller) - ni automatique, ni manuel (restriction KDE « kiosk »).
mkdir -p "$ROOT/home/pou/.config"
printf '[Daemon]\nAutolock=false\nLockOnResume=false\n' > "$ROOT/home/pou/.config/kscreenlockerrc"
mkdir -p "$ROOT/home/pou/.config"; cp "$ROOT/usr/share/skel/dot.config/ksplashrc" "$ROOT/home/pou/.config/ksplashrc"
printf '[KDE Action Restrictions]\naction/lock_screen=false\n' > "$ROOT/home/pou/.config/kdeglobals"
chown -R 1001:1001 "$ROOT/home/pou"

# ---------------------------------------------------------------------------
# Organisation façon macOS : /Applications, /Users, /Volumes, /Library,
# /System/Library/Extensions (pilotes en paquets .kext / .bundle)
python3 "$TOOLS/kexts.py" "$ROOT" "$TOOLS/kexts.txt"
mkdir -p "$ROOT/Library/Extensions" "$ROOT/Library/Application Support" "$ROOT/media"
ln -sfn usr/local/share/fonts "$ROOT/Library/Fonts"
ln -sfn ../var/db/pou/preferences "$ROOT/Library/Preferences"   # réglages système .plist (inscriptible en Live)
# Xorg lit /usr/local/etc/X11/xorg.conf.d : on le fait pointer vers /etc (inscriptible en Live)
rm -rf "$ROOT/usr/local/etc/X11/xorg.conf.d"; ln -s /etc/X11/xorg.conf.d "$ROOT/usr/local/etc/X11/xorg.conf.d"
ln -sfn home "$ROOT/Users"
ln -sfn media "$ROOT/Volumes"
sh "$ROOT/usr/local/sbin/pou-applications-maj" "$ROOT"
sh "$TOOLS/habillage.sh" "$ROOT"
# Base des paquets installés (Boutique, mises à jour) + allègement de pkg
mkdir -p "$ROOT/var/db/pkg"
[ -f "$WORKDIR/dist/pkgdb/local.sqlite" ] && install -m 0644 "$WORKDIR/dist/pkgdb/local.sqlite" "$ROOT/var/db/pkg/local.sqlite"
rm -f "$ROOT/var/db/pkg/local.sqlite-wal" "$ROOT/var/db/pkg/local.sqlite-shm"
rm -rf "$ROOT/usr/local/include/pkg" "$ROOT/usr/local/include/pkg.h" "$ROOT/usr/local/lib/libpkg.a" "$ROOT/usr/local/libdata/pkgconfig/pkg.pc" \
       "$ROOT/usr/local/etc/bash_completion.d/_pkg.bash" "$ROOT/usr/local/etc/periodic"
# Nom et icône du support d'installation (racine de l'ISO)
VOLI="$ROOT/usr/local/share/pou/volume/installeur"
cp "$VOLI"/autorun.inf "$VOLI"/pouos.ico "$VOLI"/.VolumeIcon.icns "$VOLI"/.VolumeIcon.png "$ROOT/"
# Le gestionnaire de fichiers masque les dossiers techniques (fichier .hidden)
printf '%s\n' bin boot compat conf dev entropy etc lib libexec mnt net proc rescue root sbin \
  tmp usr var home media sys COPYRIGHT > "$ROOT/.hidden"

# ---------------------------------------------------------------------------
# Taille du système (Kio), pour la barre de progression de l'installation
python3 "$TOOLS/taille.py" "$ROOT" > "$ROOT/usr/local/etc/pou/taille-systeme"

log "7/9  Mode Live (racine en lecture seule, /etc /var /home en mémoire)"
echo "/dev/iso9660/$(printf '%s' "$LABEL" | sed 's/ /%20/g') / cd9660 ro 0 0" > "$ROOT/etc/fstab"
echo "tmpfs /tmp tmpfs rw,mode=1777 0 0" >> "$ROOT/etc/fstab"
# Bannière de connexion : « pouOS/amd64 (machine) » au lieu de FreeBSD
sed -i.orig -e 's|%s/%m (%h)|pouOS/%m (%h)|' "$ROOT/etc/gettytab" && rm -f "$ROOT/etc/gettytab.orig"
touch "$ROOT/etc/diskless"
# Points de montage de la couche Linux (la racine Live est en lecture seule)
mkdir -p "$ROOT/compat/linux/dev/fd" "$ROOT/compat/linux/dev/shm" "$ROOT/compat/linux/proc" \
         "$ROOT/compat/linux/sys" "$ROOT/compat/linux/tmp" "$ROOT/compat/linux/home"
rm -rf "$ROOT/conf" && mkdir -p "$ROOT/conf/base"
for d in etc var home; do
  cp -a "$ROOT/$d" "$ROOT/conf/base/$d"
done
echo 204800  > "$ROOT/conf/base/etc/md_size"    # 100 Mo
echo 1048576 > "$ROOT/conf/base/var/md_size"    # 512 Mo
echo 2097152 > "$ROOT/conf/base/home/md_size"   # 1 Go

# ---------------------------------------------------------------------------
log "8/9  Image ISO (El Torito BIOS + EFI)"
ESP="$WORKDIR/efiboot.img"
rm -f "$ESP"
# Menu graphique (rEFInd, souris + clavier) en premier, chargeur FreeBSD ensuite
EFITMP="$WORKDIR/efi-arbre"; rm -rf "$EFITMP"
mkdir -p "$EFITMP/EFI/BOOT" "$EFITMP/EFI/pouOS/theme" "$EFITMP/EFI/pouOS/lang"
cp "$ROOT/boot/loader.efi" "$EFITMP/EFI/pouOS/loader.efi"; cp "$ROOT/boot/loader-texte.efi" "$EFITMP/EFI/pouOS/loader-texte.efi"
cp -R "$SRCDIR"/boot-efi/icons/. "$EFITMP/EFI/pouOS/theme/"
python3 "$TOOLS/refind-conf.py" "$SRCDIR/boot-efi/refind/refind_x64.efi" "$EFITMP/EFI" live fr >/dev/null
# Copie pour l'installateur (menu graphique sur le système installé)
rm -rf "$ROOT/usr/local/share/pou/efi"; mkdir -p "$ROOT/usr/local/share/pou/efi"
cp -R "$SRCDIR/boot-efi/refind" "$SRCDIR/boot-efi/icons" "$ROOT/usr/local/share/pou/efi/"
cp "$TOOLS/refind-conf.py" "$TOOLS/boot-textes.json" "$ROOT/usr/local/share/pou/efi/"
mkfs.fat -C -n POUOS "$ESP" 12288 >/dev/null
mlabel -i "$ESP" "::pouOS 1.0" 2>/dev/null || true
mcopy -s -i "$ESP" "$EFITMP/EFI" ::/
mcopy -o -i "$ESP" "$VOLI"/autorun.inf "$VOLI"/pouos.ico "$VOLI"/.VolumeIcon.icns "$VOLI"/.VolumeIcon.png ::/
cp "$ESP" "$ROOT/boot/efiboot.img"
rm -f "$ISO"
xorriso -as mkisofs -quiet -R -V "$LABEL" -publisher "Projet pouOS" \
  -iso-level 3 \
  -b boot/cdboot -no-emul-boot \
  -eltorito-alt-boot -e boot/efiboot.img -no-emul-boot \
  -o "$ISO" "$ROOT"

# ---------------------------------------------------------------------------
log "9/9  Table GPT hybride (démarrage sur clé USB / carte SD)"
python3 "$TOOLS/hybrid.py" "$ISO" "$ROOT/boot/pmbr" "$ROOT/boot/isoboot"

if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "$ISO" > "$ISO.sha256"
else
  shasum -a 256 "$ISO" > "$ISO.sha256"      # macOS
fi
log "Terminé : $ISO ($(du -h "$ISO" | cut -f1))"
