#!/bin/sh
# pouOS 1.0 — imagem RAW permanente (.img) com as duas edições (roda DENTRO da VM FreeBSD do GitHub Actions)
#
# A imagem sai do tamanho do sistema (cada partição = o que está ocupado + uma margem).
# No primeiro boot, pou_disque ajusta tudo ao disco de destino (imagem/rc/pou_disque):
#   índice 3  pouOS (amd64, Plasma)   70 % do espaço dos sistemas, cresce no lugar
#   índice 5  pouOS_Flacon (swap)      reserva do Flacon, própria, usada pelas duas edições (20 % do disco, 2–64 GiB)
#   índice 4  pouOS_Legere (i386)      30 %, levada para o fim do disco e ampliada
# Disco GPT da imagem: índice 1 ESP · índice 2 gptboot · índice 3 pouOS · índice 4 pouOS_Legere (nesta ordem física).
# O índice 3 vem primeiro na tabela: os carregadores BIOS e UEFI escolhem a edição de 64 bits;
# a Légère entra pelo menu do pouOS (como no Live).
set -eu
W="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$W/saida"; mkdir -p "$OUT"
LOG="$OUT/relatorio-imagem.txt"; : > "$LOG"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
IMG="$OUT/pouos-1.0.img"
FALHA=0

# 1. cada edição é montada numa área de trabalho grande (arquivo esparso), depois copiada para a imagem justa
rascunho() {  # $1 edição  $2 GiB  $3 rótulo  -> imprime o md
  f="$OUT/rascunho-$1.ufs"; rm -f "$f"; truncate -s "$2"G "$f"
  m=$(mdconfig -a -t vnode -f "$f"); newfs -U -L "$3" /dev/$m >/dev/null; echo $m
}
M32=$(rascunho i386 20 pouOS_Legere); mkdir -p /mnt/r32; mount -o noatime /dev/$M32 /mnt/r32
M64=$(rascunho amd64 40 pouOS);       mkdir -p /mnt/r64; mount -o noatime /dev/$M64 /mnt/r64
sh "$W/imagem/raiz.sh" i386 /mnt/r32 || { log "ERRO na raiz i386 (ver relatorio-i386.txt)"; FALHA=1; }
sh "$W/imagem/raiz.sh" amd64 /mnt/r64 || { log "ERRO na raiz amd64 (ver relatorio-amd64.txt)"; FALHA=1; }

# 1b. manifesto de cada edição montada (caminho, tamanho, sha256) para comparar com a ISO de 16/12
manifesto() {  # $1 raiz  $2 edição
  T=$(printf '\t')
  ( cd "$1" && find -x . -type f ! -path './dev/*' -print0 | xargs -0 stat -f "%N${T}%z" ) 2>>"$LOG" | sort -t "$T" -k1,1 > /tmp/tam-$2
  ( cd "$1" && find -x . -type f ! -path './dev/*' -print0 | xargs -0 sha256 -r ) 2>>"$LOG" \
    | awk -v T="$T" '{h=$1; $1=""; sub(/^ /,""); print $0 T h}' | sort -t "$T" -k1,1 > /tmp/sha-$2
  join -t "$T" /tmp/tam-$2 /tmp/sha-$2 | sed 's|^\./|/|' > "$OUT/manifesto-$2.tsv"
  ( cd "$1" && find -x . -type l ! -path './dev/*' ) | sed "s|^\./|/|; s/\$/${T}0${T}L/" >> "$OUT/manifesto-$2.tsv"
  log "manifesto $2: $(wc -l < "$OUT/manifesto-$2.tsv") arquivos"
}
manifesto /mnt/r64 amd64
manifesto /mnt/r32 i386
if [ "${MANIFESTO_SO:-0}" = 1 ]; then
  umount /mnt/r64; umount /mnt/r32
  mdconfig -d -u ${M64#md}; mdconfig -d -u ${M32#md}; rm -f "$OUT"/rascunho-*.ufs
  log "só manifesto: imagem não montada"
  [ "$FALHA" = 0 ]; exit $?
fi

# 2. tamanhos justos: ocupado + 7 % (metadados e reserva mínima de 2 % do UFS) + 512 MiB, em MiB inteiros
#    (no primeiro boot pou_disque amplia as duas partições, então a imagem não precisa de folga)
U64=$(df -m /mnt/r64 | awk 'NR==2{print $3}'); U32=$(df -m /mnt/r32 | awk 'NR==2{print $3}')
S64=$(( U64 * 107 / 100 + 512 )); S32=$(( U32 * 107 / 100 + 512 ))
log "ocupado: 64 bits ${U64} MiB, 32 bits ${U32} MiB; partições ${S64} MiB e ${S32} MiB"
umount /mnt/r64; umount /mnt/r32

rm -f "$IMG"; truncate -s $(( 1 + 260 + 1 + S64 + S32 + 2 ))M "$IMG"
MD=$(mdconfig -a -t vnode -f "$IMG")
gpart create -s gpt $MD
gpart add -t efi -i 1 -a 1m -s 260m -l pouOS_EFI $MD
gpart add -t freebsd-boot -i 2 -s 512k -l pouOS_boot $MD
gpart add -t freebsd-ufs -i 3 -a 1m -s ${S64}m -l pouOS $MD
gpart add -t freebsd-ufs -i 4 -a 1m -s ${S32}m -l pouOS_Legere $MD
gpart set -a bootme -i 3 $MD
gpart show -l $MD | tee -a "$LOG"
newfs -U -m 2 -L pouOS /dev/${MD}p3 >/dev/null
newfs -U -m 2 -L pouOS_Legere /dev/${MD}p4 >/dev/null

# 3. cópia fiel (dump/restore: donos, permissões, flags, links) e descarte dos rascunhos
copiar() {  # $1 md do rascunho  $2 partição da imagem  $3 ponto
  mkdir -p "$3"; mount -o noatime /dev/$2 "$3"
  ( cd "$3" && dump -0 -a -f - /dev/$1 2>>"$LOG" | restore -r -f - ) >>"$LOG" 2>&1 || { log "ERRO ao copiar /dev/$1"; FALHA=1; }
  rm -f "$3/restoresymtable"
}
copiar $M64 ${MD}p3 /mnt/p3
mdconfig -d -u ${M64#md}; rm -f "$OUT/rascunho-amd64.ufs"
copiar $M32 ${MD}p4 /mnt/p4
mdconfig -d -u ${M32#md}; rm -f "$OUT/rascunho-i386.ufs"
log "cópia: 64 bits $(df -m /mnt/p3 | awk 'NR==2{print $3}') MiB, 32 bits $(df -m /mnt/p4 | awk 'NR==2{print $3}') MiB"
[ -f /mnt/p3/etc/pou-imagem ] && [ -f /mnt/p4/boot/pou-legere ] || { log "ERRO: cópia incompleta"; FALHA=1; }

# 4. carregadores
gpart bootcode -b /mnt/p3/boot/pmbr -p /mnt/p3/boot/gptboot -i 2 $MD
newfs_msdos -F 32 -c 1 -L EFISYS /dev/${MD}p1 >/dev/null
mkdir -p /mnt/esp; mount -t msdosfs /dev/${MD}p1 /mnt/esp
mkdir -p /mnt/esp/EFI/BOOT /mnt/esp/EFI/FreeBSD
cp /mnt/p3/boot/loader.efi /mnt/esp/EFI/BOOT/BOOTX64.EFI
cp /mnt/p3/boot/loader.efi /mnt/esp/EFI/FreeBSD/loader.efi
umount /mnt/esp
log "ESP e gptboot gravados"

df -h /mnt/p3 /mnt/p4 | tee -a "$LOG"
umount /mnt/p3; umount /mnt/p4
fsck_ffs -p /dev/${MD}p3 >>"$LOG" 2>&1 || true
fsck_ffs -p /dev/${MD}p4 >>"$LOG" 2>&1 || true
mdconfig -d -u ${MD#md}
log "imagem pronta: $IMG ($(ls -l "$IMG" | awk '{print $5}') bytes)"
[ "$FALHA" = 0 ]
