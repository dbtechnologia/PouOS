#!/bin/sh
#
# pou-persistance — permanence du système Live : fichiers, applications téléchargées et réglages
# survivent au redémarrage (aide root).
#
#
set -u
LABEL=pou-persist
MIN=$((1024*1024*1024))        # 1 Go minimum
ENTSECT=33                     # table GPT de secours : 32 secteurs d'entrées + 1 en-tête
COUCHES="/usr/local /compat/debian /boot/modules"
ETC_LISTE="wpa_supplicant.conf rc.conf.d localtime X11/xorg.conf.d bluetooth ssh ntp.conf hosts resolv.conf.head pf.conf.d"
IDFILE=/usr/local/etc/pou/build-id
LOGF=/var/log/pou-persistance.log
journal() { echo "$(date '+%F %T') $*" >> "$LOGF"; }

disque_boot() {
  [ -n "${POU_DISQUE_LIVE:-}" ] && { echo "$POU_DISQUE_LIVE"; return; }
  p="$(glabel status 2>/dev/null | awk '/iso9660\/pouOS/ {print $3; exit}')"
  [ -n "$p" ] && { echo "$p" | sed -E 's/p[0-9]+$//; s/s[0-9]+[a-z]?$//'; return; }
  for n in $(sysctl -n kern.disks); do
    case "$n" in cd*|md*) continue ;; esac
    gpart show "$n" 2>/dev/null | grep -qE 'pouos-iso|efi|freebsd-boot' && { echo "$n"; return; }
  done
}

debut_libre() {
  d="$1"
  ligne="$(gpart show "$d" 2>/dev/null | awk '$1 == "=>" {print; exit}')"
  [ -n "$ligne" ] || return 1
  prem="$(echo "$ligne" | awk '{print $2}')"; tai="$(echo "$ligne" | awk '{print $3}')"
  dernier=$((prem + tai - 1))
  if echo "$ligne" | grep -q CORRUPT; then
    fin=$((dernier + ENTSECT + 1))                        # fin de l'image d'origine
  else
    fin=$(gpart show -p "$d" 2>/dev/null | awk -v m=0 '$4 != "free" && $3 != "-" && NF>=4 {e=$1+$2; if (e>m) m=e} END {print m}')
    [ -n "$fin" ] || fin=$((dernier + 1))
    secteurs=$(diskinfo "$d" 2>/dev/null | awk '{print $4}')
    isofin=$(iso_fin_secteurs "$d"); [ "$isofin" -gt "$fin" ] && fin=$isofin
  fi
  echo $(( (fin + 2047) / 2048 * 2048 ))
}

iso_fin_secteurs() {
  v=$(dd if=/dev/"$1" bs=2048 skip=16 count=1 2>/dev/null | od -An -tu4 -j80 -N4 | tr -d ' ')
  echo $(( ${v:-0} * 4 + 64 ))
}

libre_octets() {   # octets disponibles après l'image sur le disque $1
  d="$1"; debut="$(debut_libre "$d")" || { echo 0; return; }
  secteurs=$(diskinfo "$d" 2>/dev/null | awk '{print $4}'); secteurs=${secteurs:-0}
  l=$(( secteurs - debut - ENTSECT - 1 )); [ $l -lt 0 ] && l=0
  echo $(( l * 512 ))
}

actif() { [ -e /dev/gpt/$LABEL ] && mount | grep -q " /persist "; }
copie_mode() { [ -f /var/run/pou-persist-copie ]; }
couches_actives() { mount | grep -q "unionfs.* /usr/local\|:/.* on /usr/local (unionfs"; }

etat() {
  if [ ! -f /etc/diskless ]; then
    printf '{"possible":false,"actif":false,"libre":0,"disque":"","raison":"installe"}\n'; return
  fi
  d="$(disque_boot)"
  cou=false; mount | grep -q "on /usr/local (unionfs" && cou=true
  if [ -e /dev/gpt/$LABEL ]; then
    taille=$(df -k /persist 2>/dev/null | awk 'NR==2 {print $2*1024}'); utilise=$(df -k /persist 2>/dev/null | awk 'NR==2 {print $3*1024}')
    printf '{"possible":true,"actif":%s,"libre":0,"disque":"%s","existe":true,"couches":%s,"taille":%s,"utilise":%s,"copie":%s}\n' \
      "$(actif && echo true || echo false)" "$d" "$cou" "${taille:-0}" "${utilise:-0}" "$(copie_mode && echo true || echo false)"
    return
  fi
  [ -n "$d" ] || { printf '{"possible":false,"actif":false,"libre":0,"disque":"","raison":"aucun","couches":%s}\n' "$cou"; return; }
  l="$(libre_octets "$d")"; l=${l:-0}
  ok=false; [ "$l" -ge $MIN ] && ok=true
  printf '{"possible":%s,"actif":false,"libre":%s,"disque":"%s","existe":false,"couches":%s}\n' "$ok" "$l" "$d" "$cou"
}

# --------------------------------------------------------------------------------------------------
creer() {
  [ -f /etc/diskless ] || { echo "pas en mode Live"; exit 2; }
  [ -e /dev/gpt/$LABEL ] && { echo "existe déjà"; exit 0; }
  d="$(disque_boot)"; [ -n "$d" ] || { echo "clé introuvable"; exit 3; }
  debut="$(debut_libre "$d")" || { echo "table de partitions illisible"; exit 3; }
  l="$(libre_octets "$d")"
  [ "$l" -ge $MIN ] || { echo "espace libre insuffisant sur la clé (< 1 Go)"; exit 4; }
  gf="$(sysctl -n kern.geom.debugflags 2>/dev/null || echo 0)"; sysctl kern.geom.debugflags=16 >/dev/null 2>&1
  gpart recover "$d" >/dev/null 2>&1 || true            # la copie de secours de la GPT passe en fin de disque
  taille=""
  if [ -n "${1:-}" ] && [ "$1" -gt 0 ] 2>/dev/null; then taille="-s ${1}g"; fi
  # shellcheck disable=SC2086
  gpart add -a 1m -b "$debut" $taille -t freebsd-ufs -l $LABEL "$d" >/dev/null 2>&1 \
    || { journal "gpart add a échoué (début $debut)"; echo "gpart add a échoué"; exit 5; }
  i=0; while [ ! -e /dev/gpt/$LABEL ] && [ $i -lt 20 ]; do sleep 0.5; i=$((i+1)); done
  [ -e /dev/gpt/$LABEL ] || { echo "partition invisible"; exit 6; }
  sysctl kern.geom.debugflags="$gf" >/dev/null 2>&1
  newfs -U -t -L $LABEL /dev/gpt/$LABEL >/dev/null 2>&1 || newfs -U -L $LABEL /dev/gpt/$LABEL >/dev/null 2>&1 || { echo "newfs a échoué"; exit 7; }
  journal "partition créée sur $d à partir du secteur $debut"
  monter_persist || { echo "montage impossible"; exit 8; }
  initialiser_persist
  touch /var/run/pou-persist-copie /var/run/pou-persistant
  sync_
  ( /usr/local/libexec/pou-persistance boucle >/dev/null 2>&1 & )
  ( /usr/local/etc/rc.d/pou_memoire onestart >/dev/null 2>&1 & )
  echo ok
}

monter_persist() {
  mkdir -p /persist
  mount | grep -q " /persist " && return 0
  fsck_ffs -p /dev/gpt/$LABEL >/dev/null 2>&1
  mount -o noatime /dev/gpt/$LABEL /persist 2>>"$LOGF"
}

initialiser_persist() {
  mkdir -p /persist/home /persist/etc /persist/upper /persist/var-db-pkg
  chmod 755 /persist
  [ -f $IDFILE ] && cp -p $IDFILE /persist/.pou-build
}

tmpfs_taille() {   # mémoire pour les installations sans partition : moitié de la RAM, 8 Go au plus
  m=$(sysctl -n hw.physmem 2>/dev/null || echo 4294967296); t=$((m / 2)); [ $t -gt 8589934592 ] && t=8589934592
  echo $t
}

activer() {
  [ -f /etc/diskless ] || return 0
  i=0; while [ ! -e /dev/gpt/$LABEL ] && [ $i -lt 8 ]; do sleep 0.5; i=$((i+1)); done
  persiste=0
  if [ -e /dev/gpt/$LABEL ] && monter_persist; then persiste=1; fi
  if [ $persiste = 1 ]; then
    initialiser_persist
    if [ -f /persist/.pou-build ] && [ -f $IDFILE ] && ! cmp -s /persist/.pou-build $IDFILE; then
      anc=/persist/upper.ancien-$(date +%Y%m%d%H%M%S); mv /persist/upper "$anc" 2>/dev/null; mkdir -p /persist/upper
      mv /persist/var-db-pkg "$anc/var-db-pkg" 2>/dev/null; mkdir -p /persist/var-db-pkg
      cp -p $IDFILE /persist/.pou-build; journal "image différente : anciennes couches dans $anc"
    fi
    BASE=/persist/upper
  else
    mkdir -p /var/pou-ram
    mount | grep -q " /var/pou-ram " || mount -t tmpfs -o size=$(tmpfs_taille) tmpfs /var/pou-ram
    BASE=/var/pou-ram/upper; mkdir -p $BASE
  fi
  for c in $COUCHES; do
    [ -d "$c" ] || continue
    n=$(echo "$c" | tr / _); mkdir -p "$BASE/$n"
    mount | grep -q " on $c (unionfs" || mount -t unionfs "$BASE/$n" "$c" 2>>"$LOGF" || journal "unionfs impossible sur $c"
  done
  if [ $persiste = 1 ]; then
    [ -f /persist/var-db-pkg/local.sqlite ] || cp -Rp /var/db/pkg/. /persist/var-db-pkg/ 2>/dev/null
    mount -t nullfs /persist/var-db-pkg /var/db/pkg 2>>"$LOGF" || journal "nullfs pkg impossible"
    if [ ! -d /persist/home/pou ] && [ -z "$(ls -A /persist/home 2>/dev/null)" ]; then
      (cd /home && tar -cf - . 2>/dev/null) | (cd /persist/home && tar -xpf - 2>/dev/null)
    fi
    mount -t nullfs /persist/home /home 2>>"$LOGF" || journal "nullfs home impossible"
    [ -f /persist/volatils ] && while read -r u; do [ -n "$u" ] && [ -d "/home/$u" ] && mount -t tmpfs tmpfs "/home/$u" 2>/dev/null && chown "$u" "/home/$u" 2>/dev/null; done < /persist/volatils
    restaurer_etc
    touch /var/run/pou-persistant
    journal "permanence active (home, applications, comptes, réglages)"
  else
    journal "Live sans partition : applications installables mais perdues au redémarrage"
  fi
  /bin/sh /usr/local/sbin/pou-applications-maj >/dev/null 2>&1 &
  kldxref /boot/modules >/dev/null 2>&1
  return 0
}

fusion_passwd() {   # $1 = fichier persistant, $2 = fichier courant
  awk -F: -v OFS=: '
    NR==FNR { if ($3 >= 1001 && $1 != "nobody") p[$1]=$0; ordre[++n]=$1; next }
    { if ($1 in p) { split(p[$1], a, ":"); if ($1 == "pou") a[5]=$5; l=a[1]; for (i=2;i<=10;i++) l=l OFS a[i]; print l; vu[$1]=1 } else print }
    END { for (i=1;i<=n;i++) { u=ordre[i]; if ((u in p) && !(u in vu)) print p[u] } }
  ' "$1" "$2"
}
fusion_group() {
  awk -F: -v OFS=: '
    NR==FNR { if ($3 >= 1001 && $1 != "nogroup") p[$1]=$0; ordre[++n]=$1; next }
    { if ($1 in p) { print p[$1]; vu[$1]=1 } else print }
    END { for (i=1;i<=n;i++) { u=ordre[i]; if ((u in p) && !(u in vu)) print p[u] } }
  ' "$1" "$2"
}

restaurer_etc() {
  [ -d /persist/etc ] || return 0
  if [ -f /persist/etc/master.passwd ]; then
    fusion_passwd /persist/etc/master.passwd /etc/master.passwd > /tmp/mp.$$ && cat /tmp/mp.$$ > /etc/master.passwd
    rm -f /tmp/mp.$$
    pwd_mkdb -p /etc/master.passwd >/dev/null 2>&1
  fi
  if [ -f /persist/etc/group ]; then
    fusion_group /persist/etc/group /etc/group > /tmp/gp.$$ && cat /tmp/gp.$$ > /etc/group
    rm -f /tmp/gp.$$
  fi
  for f in $ETC_LISTE; do
    [ -e /persist/etc/$f ] || continue
    mkdir -p "/etc/$(dirname "$f")"
    cp -Rp /persist/etc/$f /etc/$(dirname "$f")/ 2>/dev/null
  done
  [ -d /persist/etc/pou ] && cp -Rp /persist/etc/pou/. /usr/local/etc/pou/ 2>/dev/null
  return 0
}

sync_etc() {
  mkdir -p /persist/etc
  cp -p /etc/master.passwd /persist/etc/master.passwd 2>/dev/null
  cp -p /etc/group /persist/etc/group 2>/dev/null
  for f in $ETC_LISTE; do
    [ -e /etc/$f ] || continue
    mkdir -p "/persist/etc/$(dirname "$f")"
    rsync -a /etc/$f /persist/etc/$(dirname "$f")/ 2>/dev/null || cp -Rp /etc/$f /persist/etc/$(dirname "$f")/ 2>/dev/null
  done
  [ -d /usr/local/etc/pou ] && { mkdir -p /persist/etc/pou; rsync -a /usr/local/etc/pou/ /persist/etc/pou/ 2>/dev/null; }
}

sync_() {
  actif || exit 0
  sync_etc
  if copie_mode; then
    for c in $COUCHES; do
      n=$(echo "$c" | tr / _)
      [ -d /var/pou-ram/upper/$n ] && rsync -a /var/pou-ram/upper/$n/ /persist/upper/$n/ 2>/dev/null
    done
    rsync -a --exclude '.cache/' /home/ /persist/home/ 2>/dev/null
    rsync -a /var/db/pkg/ /persist/var-db-pkg/ 2>/dev/null
  fi
  sync
}

boucle() {
  [ -f /var/run/pou-persist-boucle.pid ] && kill -0 "$(cat /var/run/pou-persist-boucle.pid)" 2>/dev/null && exit 0
  echo $$ > /var/run/pou-persist-boucle.pid
  while sleep 45; do actif || continue; sync_ 2>/dev/null; done
}

arreter() {
  [ -f /var/run/pou-persistant ] || exit 0
  sync_
  for c in $COUCHES; do mount | grep -q " on $c (unionfs" && umount -f "$c" 2>/dev/null; done
  umount -f /var/db/pkg 2>/dev/null; umount -f /home 2>/dev/null
  sync; umount /persist 2>/dev/null
  exit 0
}

auto() {
  [ -f /etc/diskless ] || exit 0
  [ -e /dev/gpt/$LABEL ] && exit 0
  [ -e /var/run/pou-persist-auto ] && exit 0
  touch /var/run/pou-persist-auto
  [ -f /var/db/pou/persistance-refusee ] && exit 0      # l'utilisateur l'a désactivée
  d="$(disque_boot)"; [ -n "$d" ] || exit 0
  l="$(libre_octets "$d")"; l=${l:-0}
  [ "$l" -ge $MIN ] || exit 0
  creer
}

volatil() {   # utilisateur-volatil NOM [oui|non]
  nom="${1:-}"; [ -n "$nom" ] || exit 2
  actif || exit 0
  touch /persist/volatils
  grep -vx "$nom" /persist/volatils > /persist/volatils.n; cat /persist/volatils.n > /persist/volatils; rm -f /persist/volatils.n
  [ "${2:-oui}" = oui ] && echo "$nom" >> /persist/volatils
  exit 0
}

case "${1:-etat}" in
  etat) etat ;;
  creer) shift; creer "${1:-}" ;;
  activer) activer ;;
  sync) sync_ ;;
  boucle) boucle ;;
  arreter) arreter ;;
  auto) auto ;;
  utilisateur-volatil) shift; volatil "$@" ;;
  paquets|restaurer) exit 0 ;;                  # anciennes commandes : les applications vivent maintenant dans les couches
  *) echo "usage : pou-persistance etat|creer [Go]|activer|sync|boucle|arreter|auto|utilisateur-volatil NOM [oui|non]" >&2; exit 2 ;;
esac
