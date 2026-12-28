set -eu
LOG=/tmp/at.log
die() { echo "ERREUR $*"; exit 1; }
DISQUE=$(mdconfig -a -t swap -s 64m)
gpart create -s gpt $DISQUE >/dev/null
AMORCE=/tmp/at-differee; rm -f "$AMORCE"
differer() { printf '%s\n' "$1" >> "$AMORCE"; }
differer 'gpart set -a active "$DISQUE" >>"$LOG" 2>&1 || true'
gpart add -t efi -s 1m $DISQUE >/dev/null; gpart add -t freebsd-boot -s 512k $DISQUE >/dev/null
differer 'gpart bootcode -b /boot/pmbr -p /boot/gptboot -i 2 "$DISQUE" >>"$LOG" 2>&1 || die "code de démarrage BIOS impossible sur $DISQUE."'
echo "avant: $(dd if=/dev/$DISQUE bs=446 count=1 2>/dev/null | od -An -tx1 | tr -d ' \n' | tr -d 0 | wc -c)"
while IFS= read -r c; do eval "$c"; done < "$AMORCE"
echo "apres: $(dd if=/dev/$DISQUE bs=446 count=1 2>/dev/null | od -An -tx1 | tr -d ' \n' | tr -d 0 | wc -c) $(gpart show $DISQUE | head -1)"
gpart destroy -F $DISQUE >/dev/null; mdconfig -d -u $DISQUE
