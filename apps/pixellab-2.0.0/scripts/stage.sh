#!/bin/sh
# Copia os arquivos do PixelLab para uma árvore de instalação.
#   uso: scripts/stage.sh DESTDIR PREFIX
#   ex.: scripts/stage.sh ""            /usr/local   (instala direto no sistema)
#        scripts/stage.sh build/deb     /usr         (prepara o pacote .deb)
#        scripts/stage.sh ${STAGEDIR}   ${PREFIX}    (ports do FreeBSD)
set -e
DESTDIR="${1:-}"
PREFIX="${2:-/usr/local}"
SRC=$(cd "$(dirname "$0")/.." && pwd)
R="$DESTDIR$PREFIX"

inst() { # inst MODO ORIGEM DESTINO
    mkdir -p "$(dirname "$3")"
    cp "$2" "$3"
    chmod "$1" "$3"
}

# programa (módulos Python privados, independentes de arquitetura)
find "$SRC/pixellab" -name "*.py" | while read -r f; do
    rel=${f#"$SRC/"}
    inst 644 "$f" "$R/share/pixellab/$rel"
done
inst 755 "$SRC/bin/pixellab" "$R/bin/pixellab"

# integração com a área de trabalho
inst 644 "$SRC/data/pixellab.desktop" "$R/share/applications/pixellab.desktop"
inst 644 "$SRC/data/pixellab-mime.xml" "$R/share/mime/packages/pixellab.xml"
inst 644 "$SRC/data/io.github.pixellab.PixelLab.metainfo.xml" "$R/share/metainfo/io.github.pixellab.PixelLab.metainfo.xml"
for s in 16 24 32 48 64 128 256; do
    inst 644 "$SRC/data/icons/${s}x${s}/pixellab.png" "$R/share/icons/hicolor/${s}x${s}/apps/pixellab.png"
done
inst 644 "$SRC/data/icons/pixellab.svg" "$R/share/icons/hicolor/scalable/apps/pixellab.svg"
mkdir -p "$R/share/man/man1"
gzip -9n -c "$SRC/data/man/pixellab.1" > "$R/share/man/man1/pixellab.1.gz"
chmod 644 "$R/share/man/man1/pixellab.1.gz"
inst 644 "$SRC/data/pixellab.thumbnailer" "$R/share/thumbnailers/pixellab.thumbnailer"
inst 644 "$SRC/data/pixellab-servicemenu.desktop" "$R/share/kio/servicemenus/pixellab-actions.desktop"
inst 644 "$SRC/data/pixellab-servicemenu.desktop" "$R/share/kservices5/ServiceMenus/pixellab-actions.desktop"
inst 644 "$SRC/data/pixellab-tools.json" "$R/share/pixellab/tools.json"
for f in "$SRC"/data/icons/ui/*.svg; do
    inst 644 "$f" "$R/share/pixellab/icons/$(basename "$f")"
done
[ -f "$SRC/pixellab/core/calibration.json" ] && inst 644 "$SRC/pixellab/core/calibration.json" "$R/share/pixellab/pixellab/core/calibration.json"
[ -f "$SRC/docs/benchmark.md" ] && inst 644 "$SRC/docs/benchmark.md" "$R/share/doc/pixellab/benchmark.md"
inst 644 "$SRC/README.md" "$R/share/doc/pixellab/README.md"
inst 644 "$SRC/LICENSE" "$R/share/doc/pixellab/LICENSE"
