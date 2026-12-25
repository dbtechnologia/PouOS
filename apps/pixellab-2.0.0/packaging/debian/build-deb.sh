#!/bin/sh
# Gera dist/pixellab_<versão>_all.deb
# Um único pacote "Architecture: all" serve para i386 e amd64 (x86_64),
# no Debian e no Ubuntu, porque o PixelLab é escrito em Python puro.
set -e
SRC=$(cd "$(dirname "$0")/../.." && pwd)
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$SRC/pixellab/__init__.py")
PKG=pixellab
# defina seu nome/e-mail: MAINTAINER="Nome <email@dominio>" sh build-deb.sh
MAINT="${MAINTAINER:-PixelLab <pixellab@example.org>}"
B="$SRC/build/deb/${PKG}_${VERSION}_all"
rm -rf "$B"
mkdir -p "$B/DEBIAN"

sh "$SRC/scripts/stage.sh" "$B" /usr

# documentação no formato Debian
DOC="$B/usr/share/doc/$PKG"
rm -f "$DOC/LICENSE"
cp "$SRC/packaging/debian/debian/copyright" "$DOC/copyright"
gzip -9n -c "$SRC/packaging/debian/debian/changelog" > "$DOC/changelog.gz"

SIZE=$(du -sk "$B/usr" | cut -f1)
cat > "$B/DEBIAN/control" <<EOF
Package: $PKG
Version: $VERSION
Section: graphics
Priority: optional
Architecture: all
Depends: python3 (>= 3.6), python3-pyqt5, python3-numpy, python3-pil
Recommends: python3-opencv, python3-pyqt5.qtsvg, pixellab-ia, poppler-utils, qttranslations5-l10n, desktop-file-utils, shared-mime-info
Suggests: libnotify-bin, libheif-examples, dcraw
Installed-Size: $SIZE
Maintainer: $MAINT
Homepage: https://github.com/pixellab/pixellab
Description: editor de imagens, revelador de fotos, quadro infinito e criador de imagens
 PixelLab reúne em um só aplicativo:
  * Editor em camadas: pincéis, seleções, varinha mágica, recorte, formas,
    texto, gradientes, reparo, modos de mesclagem, efeitos e ajustes.
  * Fotos: biblioteca, revelação não destrutiva, aprimoramento automático,
    curvas, cor seletiva, looks, recorte, comparação e exportação em lote.
  * Quadro: tela infinita com notas, formas, imagens, conectores e caneta.
  * Criar: imagens geradas a partir de texto em vários estilos (offline) ou
    com servidores próprios (Stable Diffusion, LocalAI) ou online.
 IA local, sem internet (com o pacote pixellab-ia): remover fundo com refino
 de cabelos, remover textos e logomarcas, remover objetos (LaMa), super
 resolução (Real-ESRGAN), redução de ruído, vetorização em SVG, assistente em
 linguagem natural integrado à IA do sistema (Ollama, llama.cpp, LocalAI) e
 serviço local para agentes de IA. Aceleração por OpenGL e OpenCL.
EOF

cat > "$B/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
    command -v py3compile >/dev/null 2>&1 && py3compile -q /usr/share/pixellab/pixellab 2>/dev/null || \
        python3 -m compileall -q /usr/share/pixellab/pixellab >/dev/null 2>&1 || true
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q /usr/share/applications || true
    command -v update-mime-database >/dev/null 2>&1 && update-mime-database /usr/share/mime || true
    command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
exit 0
EOF
cat > "$B/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
find /usr/share/pixellab -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
exit 0
EOF
cat > "$B/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = "remove" ] || [ "$1" = "purge" ]; then
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q /usr/share/applications || true
    command -v update-mime-database >/dev/null 2>&1 && update-mime-database /usr/share/mime || true
    command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
exit 0
EOF
chmod 755 "$B/DEBIAN/postinst" "$B/DEBIAN/prerm" "$B/DEBIAN/postrm"
(cd "$B" && find usr -type f -exec md5sum {} + | sort -k2 > DEBIAN/md5sums)
chmod 644 "$B/DEBIAN/md5sums" "$B/DEBIAN/control"
find "$B" -type d -exec chmod 755 {} +

mkdir -p "$SRC/dist"
OUT="$SRC/dist/${PKG}_${VERSION}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "$B" "$OUT" >/dev/null 2>&1 || \
    fakeroot dpkg-deb -Zxz --build "$B" "$OUT"
echo "$OUT"
