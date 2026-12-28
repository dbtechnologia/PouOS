#!/bin/sh
# pouOS 1.0 — junta as partes e extrai pouos-1.0.img (macOS, inclusive Mojave; também serve no Linux)
# Mac: dê dois cliques neste arquivo (ou: sh juntar.command). Linux: sh juntar.sh
cd "$(dirname "$0")" || exit 1
echo "pouOS 1.0 — conferindo as partes…"
if command -v shasum >/dev/null 2>&1; then SUM="shasum -a 256"; else SUM="sha256sum"; fi
grep 'pouos-1.0.img.tar.xz.' SHA256SUMS | while read -r h f; do
  [ -f "$f" ] || { echo "FALTA: $f — baixe todas as partes da Release"; exit 1; }
  [ "$($SUM "$f" | cut -d' ' -f1)" = "$h" ] || { echo "PARTE ESTRAGADA: $f — baixe de novo"; exit 1; }
  echo "ok  $f"
done || exit 1
echo "Juntando e extraindo (alguns minutos)…"
cat pouos-1.0.img.tar.xz.[0-9][0-9][0-9] | tar -xf - || { echo "Erro ao extrair"; exit 1; }
if grep -q ' pouos-1.0.img$' SHA256SUMS; then
  [ "$($SUM pouos-1.0.img | cut -d' ' -f1)" = "$(grep ' pouos-1.0.img$' SHA256SUMS | cut -d' ' -f1)" ] \
    && echo "pouos-1.0.img conferida." || { echo "pouos-1.0.img não confere"; exit 1; }
fi
echo "Pronto: $(pwd)/pouos-1.0.img — grave num pendrive ou disco (balenaEtcher, Rufus em modo DD ou dd)."
