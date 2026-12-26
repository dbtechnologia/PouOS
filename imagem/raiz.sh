#!/bin/sh
# pouOS 1.0 — monta a raiz permanente de uma edição (roda DENTRO da VM FreeBSD do GitHub Actions)
# uso: sh imagem/raiz.sh amd64|i386
set -eu
ED="$1"
W="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$W/saida"; mkdir -p "$OUT"
LOG="$OUT/relatorio-$ED.txt"; : > "$LOG"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
if [ "$ED" = amd64 ]; then REL=15.1-RELEASE; ABI=FreeBSD:15:amd64; OSV=1501000; ROTULO=pouos
else REL=14.5-RELEASE; ABI=FreeBSD:14:i386; OSV=1405000; ROTULO=pouos-legere; fi
R=/mnt/raiz-$ED; mkdir -p "$R"
UFS="$OUT/raiz-$ED.ufs"; rm -f "$UFS"; truncate -s 40G "$UFS"
MD=$(mdconfig -a -t vnode -f "$UFS"); newfs -U -j -L "$ROTULO" /dev/$MD >/dev/null; mount -o noatime /dev/$MD "$R"
log "raiz $ED em /dev/$MD ($UFS)"

# 1. base oficial do FreeBSD
for c in base kernel; do
  fetch -q -o /tmp/$c-$ED.txz "https://download.freebsd.org/releases/$ED/$REL/$c.txz"
  tar -xpf /tmp/$c-$ED.txz -C "$R"; rm -f /tmp/$c-$ED.txz
done
cp /etc/resolv.conf "$R/etc/"
log "base $REL instalada: $(du -sh "$R" | cut -f1)"

# 2. pacotes (lista da entrega de 16/12; versões atuais do repositório oficial)
export ASSUME_ALWAYS_YES=yes IGNORE_OSVERSION=yes
P="pkg -o ABI=$ABI -o OSVERSION=$OSV -r $R"
mkdir -p "$R/usr/local/etc/pkg/repos"
$P update -f >>"$LOG" 2>&1
$P rquery -a '%n' | sort -u > /tmp/disp-$ED
cut -d' ' -f1 "$W/pacotes/$ED.txt" | sort -u > /tmp/quer-$ED
comm -12 /tmp/quer-$ED /tmp/disp-$ED > /tmp/inst-$ED
comm -23 /tmp/quer-$ED /tmp/disp-$ED > "$OUT/pacotes-ausentes-$ED.txt"
log "pacotes: $(wc -l < /tmp/quer-$ED) pedidos, $(wc -l < /tmp/inst-$ED) disponíveis, $(wc -l < "$OUT/pacotes-ausentes-$ED.txt") ausentes (pacotes-ausentes-$ED.txt)"
# em lotes: um pacote com problema não derruba os outros
split -l 150 /tmp/inst-$ED /tmp/lote-$ED-
for l in /tmp/lote-$ED-*; do
  if ! $P install -y $(cat "$l") >>"$LOG" 2>&1; then
    log "lote $l falhou; instalando um a um"
    for n in $(cat "$l"); do $P install -y "$n" >>"$LOG" 2>&1 || echo "$n" >> "$OUT/pacotes-falharam-$ED.txt"; done
  fi
done
$P clean -a -y >/dev/null 2>&1 || true
log "pacotes instalados: $($P query -a '%n' | wc -l); tamanho $(du -sh "$R" | cut -f1)"

# 3. arquivos do pouOS (versão em vigor da ISO de 16/12)
cp -a "$W/sistema/$ED/." "$R/"
# o /etc real do Live vem de /conf/base/etc
[ -d "$R/conf/base/etc" ] && cp -a "$R/conf/base/etc/." "$R/etc/"
log "arquivos pouOS aplicados: $(find "$W/sistema/$ED" -type f | wc -l)"

df -h "$R" | tee -a "$LOG"
umount "$R"; mdconfig -d -u ${MD#md}
log "fim $ED"
