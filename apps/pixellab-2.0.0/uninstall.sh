#!/bin/sh
# Remove uma instalação feita com install.sh.
#   sudo ./uninstall.sh          (instalação no sistema, /usr/local)
#   ./uninstall.sh --user        (instalação em ~/.local)
#   Seus quadros, looks e edições em ~/.local/share/pixellab são preservados.
set -e
PREFIX="${PREFIX:-/usr/local}"
[ "$1" = "--user" ] && PREFIX="$HOME/.local"
M="$PREFIX/share/pixellab/MANIFEST"
if [ ! -f "$M" ]; then
    echo "Instalação não encontrada em $PREFIX." >&2
    exit 1
fi
while read -r f; do
    [ -n "$f" ] && rm -f "$f"
done < "$M"
rm -f "$M"
rm -rf "$PREFIX/share/pixellab" "$PREFIX/share/doc/pixellab"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$PREFIX/share/applications" || true
command -v update-mime-database >/dev/null 2>&1 && update-mime-database "$PREFIX/share/mime" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t -f "$PREFIX/share/icons/hicolor" || true
echo "PixelLab removido de $PREFIX."
