#!/bin/sh
# Regénère seulement l'ISO à partir d'une racine déjà construite
# (après une petite modification). Usage : repack.sh WORKDIR
set -eu
W="$1"; ROOT="$W/root"; ISO="$W/pouos-0.1-amd64.iso"
TOOLS="$(cd "$(dirname "$0")" && pwd)"
rm -f "$ISO"
xorriso -as mkisofs -quiet -R -V "pouOS 1.0 installer" -publisher "Projet pouOS" -iso-level 3 \
  -b boot/cdboot -no-emul-boot -eltorito-alt-boot -e boot/efiboot.img -no-emul-boot \
  -o "$ISO" "$ROOT"
python3 "$TOOLS/hybrid.py" "$ISO" "$ROOT/boot/pmbr" "$ROOT/boot/isoboot"
sha256sum "$ISO" > "$ISO.sha256"
