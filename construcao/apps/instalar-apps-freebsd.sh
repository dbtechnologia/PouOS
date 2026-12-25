#!/bin/sh
# pouOS (build.sh, FreeBSD nativo — edição Légère i386 e também amd64) : instala os três aplicativos DENTRO da raiz (chroot).
# Usa os instaladores oficiais de cada programa (dependências via pkg, compilação do Sinusoïdale no próprio FreeBSD).
# Uso (dentro do chroot) : sh /tmp/apps/instalar-apps-freebsd.sh
set -e
D=/tmp/apps; T=$(mktemp -d); cd "$T"
mkdir pl di sn
tar -xzf "$D/fontes/pixellab-1.0.0-fonte.tar.gz" -C pl
tar -xzf "$D/fontes/directeur-0.5.0.tar.gz" -C di
tar -xzf "$D/fontes/sinusoidale-1.2.1.tar.gz" -C sn
pkg install -y python3 || true
( cd pl/pixellab-1.0.0 && sh install.sh )                       # py*-qt5-pyqt, numpy, pillow + programa
( cd di/directeur && sh install.sh )                           # instala as dependências (pkg) e o programa
( cd sn/sinusoidale-1.2.1 && sh packaging/freebsd/build-pkg.sh ) # cmake, sdl2, lilv, compila e faz pkg add
# o launcher do Directeur chama "python3" ; no FreeBSD o executável é pythonX.Y
PY=$(python3 -c 'import sys;print("python%d.%d"%sys.version_info[:2])' 2>/dev/null || echo python3)
sed -i '' "s|\${DIRECTEUR_PYTHON:-python3}|\${DIRECTEUR_PYTHON:-$PY}|" /usr/local/bin/directeur 2>/dev/null || true
cd /; rm -rf "$T"
