#!/bin/sh
# enregistre tous les paquets du système dans une base pkg (exécuté dans la VM)
M=/mnt; P=/tmp/pkg-static; cp $M/pkg-static $P; chmod +x $P
mkdir -p $M/db; : > $M/reg.log; n=0; ko=0
for f in $M/man/*.json; do
  if $P -o PKG_DBDIR=$M/db -o PKG_CACHEDIR=/tmp/pc register -d -M "$f" -i / >> $M/reg.log 2>&1; then n=$((n+1)); else ko=$((ko+1)); echo "KO $f" >> $M/reg.log; fi
  [ $((n % 50)) = 0 ] && echo "progres $n ko=$ko" > $M/progres.txt
done
echo "fini ok=$n ko=$ko" > $M/progres.txt
for t in $(cat $M/top.txt); do $P -o PKG_DBDIR=$M/db set -y -A 0 "$t" >> $M/reg.log 2>&1; done
echo "top fait" >> $M/progres.txt; sync
