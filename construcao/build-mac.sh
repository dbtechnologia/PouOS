#!/bin/sh
#
# pouOS — construction de l'ISO sur macOS (testé pour Mojave 10.14 et plus).
#
#   sudo ./build-mac.sh
#
# Prérequis (MacPorts, qui fournit encore des paquets pour Mojave) :
#   sudo port install xorriso libarchive dosfstools mtools curl python312 py312-pip \
#                     glib2 shared-mime-info mkfontscale mkfontdir desktop-file-utils
#   sudo port select --set python3 python312
#   sudo python3 -m pip install zstandard pyelftools
#
# Pourquoi un script à part : le disque d'un Mac ne distingue pas les
# majuscules des minuscules et une image disque ignore les propriétaires
# des fichiers. FreeBSD a besoin des deux. On construit donc dans une image
# « APFS sensible à la casse » avec les propriétaires activés, puis on
# appelle build-linux.sh, qui est portable.
#
set -eu

SRCDIR="$(cd "$(dirname "$0")" && pwd)"
# Dossier personnel de l'utilisateur qui a lancé sudo
UTIL="${SUDO_USER:-$(id -un)}"
UHOME="$(eval echo "~$UTIL")"
IMAGE="${IMAGE:-$UHOME/PouBuild.sparseimage}"
VOLUME="/Volumes/PouBuild"
TAILLE="${TAILLE:-45g}"

log() { printf '\033[1;34m[pou]\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m[pou] erreur :\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(uname -s)" = Darwin ] || die "ce script est pour macOS (sur Linux : build-linux.sh)."
[ "$(id -u)" = 0 ] || die "lancez-le avec sudo."

# Outils MacPorts avant ceux du système (le bsdtar de Mojave ne lit pas le zstd)
export PATH="/opt/local/bin:/opt/local/sbin:/opt/local/libexec/gnubin:$PATH"

# Espace libre : environ 45 Go (paquets, système déplié, ISO)
LIBRE_GO=$(df -g "$(dirname "$IMAGE")" | awk 'NR == 2 { print $4 }')
[ "${LIBRE_GO:-0}" -ge 45 ] || die "il faut environ 45 Go libres (disponible : ${LIBRE_GO} Go)."

if [ ! -d "$VOLUME" ]; then
  if [ ! -f "$IMAGE" ]; then
    log "Création du volume de travail sensible à la casse ($TAILLE, croît à la demande)"
    hdiutil create -size "$TAILLE" -type SPARSE -fs "Case-sensitive APFS" \
      -volname PouBuild "${IMAGE%.sparseimage}" >/dev/null
  fi
  log "Montage de $IMAGE"
  hdiutil attach -owners on "$IMAGE" >/dev/null
fi
[ -d "$VOLUME" ] || die "le volume $VOLUME n'est pas monté."
# Les propriétaires (root, wheel, operator…) doivent être conservés
diskutil enableOwnership "$VOLUME" >/dev/null

log "Construction dans $VOLUME"
WORKDIR="$VOLUME/build" sh "$SRCDIR/build-linux.sh"

ISO=$(ls -t "$VOLUME"/build/pouos-*-amd64.iso | head -n 1)
DEST="$UHOME/Desktop"
[ -d "$DEST" ] || DEST="$UHOME"
cp "$ISO" "$ISO.sha256" "$DEST/"
chown "$UTIL" "$DEST/$(basename "$ISO")" "$DEST/$(basename "$ISO").sha256"
log "ISO copiée dans $DEST : $(basename "$ISO")"
log "Pour libérer l'espace : hdiutil detach $VOLUME && rm $IMAGE"
