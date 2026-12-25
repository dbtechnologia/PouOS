#!/bin/sh
# Gera dist/pixellab-ia_<versão>_all.deb com os modelos de IA (funcionam offline).
# Uso: sh packaging/debian/build-ia-deb.sh PASTA_DOS_MODELOS
set -e
SRC=$(cd "$(dirname "$0")/../.." && pwd)
MODELS=${1:-$SRC/models}
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$SRC/pixellab/__init__.py")
MAINT="${MAINTAINER:-PixelLab <pixellab@example.org>}"
[ -n "$VERSION" ] || { echo "versão não encontrada" >&2; exit 1; }
B="$SRC/build/deb/pixellab-ia_${VERSION}_all"
case "$B" in "$SRC"/build/deb/*) rm -rf "$B" ;; esac
mkdir -p "$B/DEBIAN" "$B/usr/share/pixellab/models" "$B/usr/share/doc/pixellab-ia"
for f in isnet-general-use.onnx u2netp.onnx realesrgan-general-x4v3.onnx lama_fp32.onnx text_detection_ppocrv3.onnx; do
    if [ -f "$MODELS/$f" ]; then
        install -m 644 "$MODELS/$f" "$B/usr/share/pixellab/models/$f"
    else
        echo "aviso: $f não encontrado em $MODELS" >&2
    fi
done
install -m 644 "$SRC/packaging/models/LICENSES.md" "$B/usr/share/doc/pixellab-ia/LICENSES.md"
install -m 644 "$SRC/packaging/models/copyright" "$B/usr/share/doc/pixellab-ia/copyright"
gzip -9n -c "$SRC/packaging/models/changelog" > "$B/usr/share/doc/pixellab-ia/changelog.gz"
chmod 644 "$B/usr/share/doc/pixellab-ia/changelog.gz"
SIZE=$(du -sk "$B/usr" | cut -f1)
{
    echo "Package: pixellab-ia"
    echo "Version: $VERSION"
    echo "Section: graphics"
    echo "Priority: optional"
    echo "Architecture: all"
    echo "Depends: pixellab (>= 2.0)"
    echo "Recommends: python3-opencv"
    echo "Installed-Size: $SIZE"
    echo "Maintainer: $MAINT"
    echo "Homepage: https://github.com/pixellab/pixellab"
    echo "Description: modelos de IA do PixelLab (funcionam sem internet)"
    echo " Modelos ONNX executados no próprio computador pelo OpenCV (todas as"
    echo " arquiteturas) ou pelo ONNX Runtime:"
    echo "  * IS-Net e U2-Net-p - remover fundo e selecionar objeto"
    echo "  * PP-OCRv3 - detecção de textos (remover textos e logomarcas)"
    echo "  * LaMa - remoção de objetos (requer ONNX Runtime)"
    echo "  * Real-ESRGAN - super resolução"
} > "$B/DEBIAN/control"
(cd "$B" && find usr -type f -exec md5sum {} + | sort -k2 > DEBIAN/md5sums)
chmod 644 "$B/DEBIAN/md5sums" "$B/DEBIAN/control"
find "$B" -type d -exec chmod 755 {} +
mkdir -p "$SRC/dist"
OUT="$SRC/dist/pixellab-ia_${VERSION}_all.deb"
dpkg-deb --root-owner-group -Zxz -z6 --build "$B" "$OUT" >/dev/null
echo "$OUT"
