#!/bin/sh
# Remonta l'ISO amd64 à partir des 31 parties .tar.xz de la livraison précédente (flux : rien d'autre n'est écrit sur disque)
set -e
E=/home/claude/envio; OUT=/home/claude/pouiso/pouos-0.1-amd64.iso
rm -f "$OUT"
for p in $(ls $E/pouos-0.1-amd64.part*.tar.xz | sort); do
  tar -xOf "$p" --wildcards '*.piece*' >> "$OUT"
  echo "$p ok $(stat -c %s "$OUT")"
done
echo "sha256 attendu : $(cut -d' ' -f1 $E/pouos-0.1-amd64.iso.sha256)"
sha256sum "$OUT"
