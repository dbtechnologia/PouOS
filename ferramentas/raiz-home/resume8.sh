#!/bin/bash
set -eu
SRCDIR=/home/claude/pou-build; POU_VERSION=0.1; WORKDIR=/home/claude/pouiso; LABEL="pouOS 1.0 installer"
ISO="$WORKDIR/pouos-${POU_VERSION}-amd64.iso"; ROOT="$WORKDIR/root"; TOOLS="$SRCDIR/tools"
VOLI="$ROOT/usr/local/share/pou/volume/installeur"
log() { printf '\033[1;34m[pou]\033[0m %s\n' "$*"; }
cd "$WORKDIR"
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
