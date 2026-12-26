#!/bin/sh
# pouOS 1.0 — imagem RAW permanente (.img) com as duas edições (roda DENTRO da VM FreeBSD do GitHub Actions)
# Disco GPT:
#   índice 1  efi            ESP (UEFI 64 bits: loader.efi do pouOS)
#   índice 2  freebsd-boot   gptboot (BIOS)
#   índice 4  freebsd-ufs    pouOS_Legere (i386, XFCE)      — antes no disco
#   índice 3  freebsd-ufs    pouOS (amd64, Plasma, bootme)  — último no disco: cresce no primeiro boot (growfs)
# O índice 3 vem primeiro na tabela, então os carregadores BIOS e UEFI escolhem a edição de 64 bits;
# a Légère entra pelo menu do pouOS (como no Live).
set -eu
W="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$W/saida"; mkdir -p "$OUT"
LOG="$OUT/relatorio-imagem.txt"; : > "$LOG"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
IMG="$OUT/pouos-1.0.img"
T32=${T32:-12}; T64=${T64:-24}   # GiB; o espaço livre (zeros) quase não pesa depois do xz
rm -f "$IMG"; truncate -s $((T32 + T64 + 1))G "$IMG"
MD=$(mdconfig -a -t vnode -f "$IMG")
gpart create -s gpt $MD
gpart add -t efi -i 1 -a 1m -s 260m -l pouOS_EFI $MD
gpart add -t freebsd-boot -i 2 -s 512k -l pouOS_boot $MD
gpart add -t freebsd-ufs -i 4 -a 1m -s ${T32}g -l pouOS_Legere $MD
gpart add -t freebsd-ufs -i 3 -a 1m -l pouOS $MD
gpart set -a bootme -i 3 $MD
gpart show -l $MD | tee -a "$LOG"
newfs -U -j -L pouOS_Legere /dev/${MD}p4 >/dev/null
newfs -U -j -L pouOS /dev/${MD}p3 >/dev/null
mkdir -p /mnt/p3 /mnt/p4
mount -o noatime /dev/${MD}p4 /mnt/p4
mount -o noatime /dev/${MD}p3 /mnt/p3

FALHA=0
sh "$W/imagem/raiz.sh" i386 /mnt/p4 || { log "ERRO na raiz i386 (ver relatorio-i386.txt)"; FALHA=1; }
sh "$W/imagem/raiz.sh" amd64 /mnt/p3 || { log "ERRO na raiz amd64 (ver relatorio-amd64.txt)"; FALHA=1; }

# carregadores
gpart bootcode -b /mnt/p3/boot/pmbr -p /mnt/p3/boot/gptboot -i 2 $MD
newfs_msdos -F 32 -c 1 -L EFISYS /dev/${MD}p1 >/dev/null
mkdir -p /mnt/esp; mount -t msdosfs /dev/${MD}p1 /mnt/esp
mkdir -p /mnt/esp/EFI/BOOT /mnt/esp/EFI/FreeBSD
cp /mnt/p3/boot/loader.efi /mnt/esp/EFI/BOOT/BOOTX64.EFI
cp /mnt/p3/boot/loader.efi /mnt/esp/EFI/FreeBSD/loader.efi
umount /mnt/esp
log "ESP e gptboot gravados"

df -h /mnt/p3 /mnt/p4 | tee -a "$LOG"
U64=$(df -k /mnt/p3 | awk 'NR==2{print $3}'); U32=$(df -k /mnt/p4 | awk 'NR==2{print $3}')
umount /mnt/p3; umount /mnt/p4
fsck_ffs -p /dev/${MD}p3 >>"$LOG" 2>&1 || true
fsck_ffs -p /dev/${MD}p4 >>"$LOG" 2>&1 || true
mdconfig -d -u ${MD#md}
log "imagem pronta: $IMG ($(ls -l "$IMG" | awk '{print $5}') bytes; usado 64 bits $((U64/1024)) MiB, 32 bits $((U32/1024)) MiB)"
[ "$FALHA" = 0 ]
