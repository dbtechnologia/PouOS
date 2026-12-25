#!/bin/sh
# Gera um pacote binário do FreeBSD (dist/pixellab-<versão>.pkg).
# Rode NO FreeBSD (i386 ou amd64). O pacote é independente de arquitetura.
#
#   sh packaging/freebsd/build-pkg.sh
#   sudo pkg install py311-qt5-pyqt py311-numpy py311-pillow opencv   # dependências
#   sudo pkg add dist/pixellab-1.0.0.pkg
set -e
SRC=$(cd "$(dirname "$0")/../.." && pwd)
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$SRC/pixellab/__init__.py")
PREFIX=/usr/local
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT

sh "$SRC/scripts/stage.sh" "$STAGE" "$PREFIX"

MAJOR=$(freebsd-version -u 2>/dev/null | cut -d. -f1)
[ -n "$MAJOR" ] || MAJOR=$(uname -r | cut -d. -f1)
PYV=$(python3 -c 'import sys; print("%d%d" % sys.version_info[:2])' 2>/dev/null || echo 311)

depver() { # versão instalada/no repositório, ou 0
    v=$(pkg query %v "$1" 2>/dev/null || pkg rquery %v "$1" 2>/dev/null | head -1)
    echo "${v:-0}"
}

PLIST="$STAGE/plist"
(cd "$STAGE$PREFIX" && find . -type f | sed "s|^\./|$PREFIX/|" | sort) > "$PLIST"

M="$STAGE/+MANIFEST"
cat > "$M" <<EOF
name: pixellab
version: "$VERSION"
origin: graphics/pixellab
comment: "Editor de imagens, revelador de fotos, quadro infinito e criador de imagens"
www: "https://github.com/pixellab/pixellab"
maintainer: "pixellab@example.org"
prefix: "$PREFIX"
abi: "FreeBSD:$MAJOR:*"
arch: "freebsd:$MAJOR:*"
licenselogic: "single"
licenses: [ "MIT" ]
categories: [ "graphics", "python" ]
desc: <<EOD
PixelLab reúne em um só aplicativo edição de imagens em camadas, revelação
de fotos não destrutiva com looks e edição em lote, um quadro infinito para
organizar ideias e a criação de imagens a partir de texto. As ferramentas
inteligentes rodam localmente, sem internet.
EOD
deps: {
  "py${PYV}-qt5-pyqt": { origin: "devel/py-qt5-pyqt", version: "$(depver py${PYV}-qt5-pyqt)" },
  "py${PYV}-numpy": { origin: "math/py-numpy", version: "$(depver py${PYV}-numpy)" },
  "py${PYV}-pillow": { origin: "graphics/py-pillow", version: "$(depver py${PYV}-pillow)" },
  "opencv": { origin: "graphics/opencv", version: "$(depver opencv)" },
}
messages: [ { message: <<EOD
PixelLab instalado. Opcionais que ampliam os formatos e a IA:
  pkg install poppler-utils libheif dcraw      # PDF, HEIC/AVIF (iPhone) e RAW de câmera
  pixellab --cli importar-modelos pixellab-ia_*.deb   # modelos de IA offline
  pip install onnxruntime                       # IA mais rápida e remoção de objetos LaMa
EOD
} ]
scripts: {
  post-install: <<EOD
update-desktop-database -q $PREFIX/share/applications >/dev/null 2>&1 || true
update-mime-database $PREFIX/share/mime >/dev/null 2>&1 || true
gtk-update-icon-cache -q -t -f $PREFIX/share/icons/hicolor >/dev/null 2>&1 || true
EOD
  post-deinstall: <<EOD
update-desktop-database -q $PREFIX/share/applications >/dev/null 2>&1 || true
update-mime-database $PREFIX/share/mime >/dev/null 2>&1 || true
EOD
}
EOF

mkdir -p "$SRC/dist"
pkg create -M "$M" -r "$STAGE" -p "$PLIST" -o "$SRC/dist"
ls -1 "$SRC"/dist/pixellab-"$VERSION"*.pkg
