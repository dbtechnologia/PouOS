#!/bin/sh
# Empacota a ISO universal em partes .tar.xz < 190 MB. Reaproveita as partes antigas 01..29 (fatias idênticas, conferido por sha256) ;
# recomprime a parte 00 (GPT/PVD/diretório alterados) e todo o resto (final do volume amd64 + partição i386).
set -e
ISO=/home/claude/pouiso/pouos-0.1-universal.iso
E=/home/claude/envio; N=$E/novo; R=$E/raw
LIM=190000000
mkdir -p $N $R
# 1) reaproveitar 01..29
for i in $(seq 1 29); do
  nn=$(printf %02d $i)
  [ -f $E/pouos-0.1-amd64.part$nn.tar.xz ] && mv $E/pouos-0.1-amd64.part$nn.tar.xz $N/pouos-0.1-universal.part$nn.tar.xz
done
echo "reaproveitadas: $(ls $N | wc -l)"
cd $R
# 2) parte 00 (700 MiB) e depois o resto, a partir do fim da fatia 29 (12661555200 = 12075 MiB)
comp() {  # comp NN OFF_MIB COUNT_MIB|0(=até o fim)  -> grava ../novo/..partNN ; devolve 0 se coube
  nn=$1; off=$2; cnt=$3
  p=pouos-0.1-universal.iso.piece$nn
  if [ "$cnt" = 0 ]; then dd if="$ISO" of=$p bs=1M skip=$off status=none; else dd if="$ISO" of=$p bs=1M skip=$off count=$cnt status=none; fi
  out=$N/pouos-0.1-universal.part$nn.tar.xz
  tar -cf - $p | nice -n 5 xz -T2 -3 -c > "$out.tmp"
  t=$(stat -c %s "$out.tmp"); rm -f $p
  if [ $t -le $LIM ]; then mv "$out.tmp" "$out"; echo "part$nn off=${off}Mi cnt=${cnt}Mi -> $t"; return 0; fi
  rm -f "$out.tmp"; return 1
}
# parte 00 : 700 MiB no máximo, divide se passar
comp 00 0 700 || { echo "parte 00 passou de 190 MB"; exit 1; }
TOTAL_MIB=$(( ($(stat -c %s "$ISO") + 1048575) / 1048576 ))
off=11488   # 12661555200 / 1048576 = 12075 -> mas a fatia 30 começa em 12075 MiB
off=12075
n=30
while [ $off -lt $TOTAL_MIB ]; do
  cnt=700
  while :; do
    rest=$((TOTAL_MIB - off)); [ $cnt -ge $rest ] && arg=0 || arg=$cnt
    nn=$(printf %02d $n)
    if comp $nn $off $arg; then break; fi
    cnt=$((cnt / 2)); [ $cnt -ge 22 ] || { echo "não coube nem com 22 MiB"; exit 1; }
  done
  [ "$arg" = 0 ] && break
  off=$((off + cnt)); n=$((n + 1))
done
echo "TOTAL $((n + 1)) partes"
