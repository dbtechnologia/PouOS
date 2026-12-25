#!/bin/sh
# pouOS (build-linux-i386.sh, i386) : compila o Sinusoïdale e instala PixelLab, Directeur e Sinusoïdale na raiz da imagem.
# Uso : construir-apps.sh RAIZ WORKDIR      (chamado antes da atualização dos caches MIME/ícones/.desktop)
# Precisa de dist/base.txz, dist/site/packagesite.yaml e pkgs/*.pkg (sdl2, lilv, mesa-libs…) do passo 2 do build.
set -eu
RAIZ="$1"; W="$2"; AQUI="$(cd "$(dirname "$0")" && pwd)"
SR="$W/sysroot-apps"; B="$W/build-sinusoidale"
command -v cmake >/dev/null && command -v clang++ >/dev/null && command -v ld.lld >/dev/null || {
  echo "[pou] cmake, clang e lld são necessários para compilar o Sinusoïdale (apt install cmake clang lld)"; exit 1; }
# 1. sysroot FreeBSD enxuto : base + as bibliotecas de que o Sinusoïdale depende
chattr -R -i "$SR" 2>/dev/null || true; rm -rf "$SR"; mkdir -p "$SR"
bsdtar -xpf "$W/dist/base.txz" -C "$SR" --exclude './usr/share' --exclude './usr/tests' --exclude './usr/lib/debug' \
  --exclude './boot' --exclude './rescue' --exclude './usr/lib32' --exclude './usr/libexec' --exclude './usr/bin' \
  --exclude './usr/sbin' --exclude './sbin' --exclude './bin' 2>/dev/null
python3 - "$W" <<'P' > "$W/sysroot-apps.txt"
import json, sys
site = {}
for l in open(sys.argv[1] + "/dist/site/packagesite.yaml"):
    p = json.loads(l); site[p["name"]] = p
seen, ordem = set(), []
def v(n):
    if n in seen or n not in site or n.startswith(("llvm", "python", "perl", "spirv", "py3", "vulkan", "mesa-dri")): return
    seen.add(n)
    for d in site[n].get("deps", {}): v(d)
    ordem.append(n)
for r in ("sdl2", "lilv", "lv2", "mesa-libs", "libglvnd"): v(r)
print("\n".join(ordem))
P
while read -r n; do
  [ -f "$W/pkgs/$n.pkg" ] && bsdtar -xpf "$W/pkgs/$n.pkg" -C "$SR" --exclude '+*' --exclude 'usr/local/share/man' --exclude 'usr/local/share/doc' 2>/dev/null || true
done < "$W/sysroot-apps.txt"
# 2. compilação cruzada
export POU_ABI="FreeBSD:14:i386" POU_SYSROOT="$SR" PKG_CONFIG_SYSROOT_DIR="$SR" PKG_CONFIG_LIBDIR="$SR/usr/local/libdata/pkgconfig:$SR/usr/libdata/pkgconfig"
SRC="$W/fonte-sinusoidale"; rm -rf "$SRC" "$B"; mkdir -p "$SRC"; tar -xzf "$AQUI/fontes/sinusoidale-1.2.1.tar.gz" -C "$SRC" --strip-components=1
cmake -S "$SRC" -B "$B" -DCMAKE_TOOLCHAIN_FILE="$AQUI/toolchain-freebsd-i386.cmake" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local >/dev/null
cmake --build "$B" -j "$(nproc)" >/dev/null
# 3. instalação na raiz + manifestos para a base do pkg
mkdir -p "$W/manifests"
python3 "$AQUI/montar-apps.py" "$RAIZ" "$W/manifests-apps" "$W/dist/site/packagesite.yaml" "$B" 312
cp "$W"/manifests-apps/pixellab.json "$W"/manifests-apps/directeur.json "$W"/manifests-apps/sinusoidale.json "$W/manifests/"
chattr -R -i "$SR" 2>/dev/null || true; rm -rf "$SR" "$SRC"
echo "[pou] PixelLab, Directeur e Sinusoïdale instalados"
