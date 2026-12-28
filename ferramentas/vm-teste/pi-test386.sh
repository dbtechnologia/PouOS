#!/bin/sh
#
# pou-install — installe pouOS depuis le système Live vers un disque
# (HD, SSD, NVMe, carte SD, eMMC ou clé USB).
#
# Interface texte (bsddialog) ; l'assistant graphique pouOS appelle ce même
# script en mode non interactif :
#
#   pou-install                          assistant interactif (texte)
#   pou-install --auto fichier.conf      sans questions (voir exemple en bas)
#   pou-install --lister-disques         disques installables, une ligne chacun :
#                                        périphérique|description|octets|octets libres|efi(0/1)
#
# En mode --auto, la progression est écrite sur la sortie standard :
#   POURCENT <0-100> <message>
#
# Méthodes :
#   effacer  efface tout le disque (GPT : EFI + boot BIOS + swap + racine)
#   cote     utilise l'espace libre à côté de Windows/Linux (réduire la
#            partition d'abord dans Windows : Gestion des disques)
#   manuel   éditeur de partitions de FreeBSD (bsdinstall partedit)
#
set -eu

CIBLE=/mnt
SRC=/tmp/pou-source
TITRE="Installer pouOS"
LOG=/tmp/pou-install.log

die() {
  echo "ERREUR $*"
  echo "[pou-install] erreur : $*" >> "$LOG"
  bsddialog --title "$TITRE" --msgbox "Erreur : $*\n\nJournal : $LOG" 10 60 2>/dev/null || true
  exit 1
}
log() { echo "[pou-install] $*" | tee -a "$LOG"; }

# bsddialog écrit le choix sur stderr : on l'échange avec stdout
dlg() { bsddialog --title "$TITRE" "$@" 3>&1 1>&2 2>&3; }

AUTO=0
[ "${1:-}" = "--auto" ] && AUTO=1
CONF_AUTO="${2:-}"

# Progression lisible par l'assistant graphique
etape() { echo "POURCENT $1 $2"; echo "[pou-install] $2" >> "$LOG"; }

# Ajoute une partition et renvoie le nom réel du périphérique (ex. nda0p2).
# On n'écrit jamais via /dev/gpt/<étiquette> juste après gpart : GEOM recrée
# ces étiquettes et refuse l'écriture (« Operation not permitted »).
ajout() {
  gpart add "$@" | awk '/ added/ { print $1 }'
}

gptid() {
  # $1 = périphérique de partition (ex. nda0p1) -> /dev/gptid/<rawuuid>
  u=$(gpart list "$DISQUE" | awk -v p="$1" '
    / Name: / { cur = ($NF == p) }
    cur && $1 == "rawuuid:" { print $2; exit }')
  if [ -n "$u" ]; then echo "/dev/gptid/$u"; else echo "/dev/$1"; fi
}

# shellcheck disable=SC1091
[ -r /var/db/pou/profil ] && . /var/db/pou/profil
FS="${FS_RECOMMANDE:-zfs}"
DEMARRAGE="${DEMARRAGE:-$(sysctl -n machdep.bootmethod)}"
BUREAU="$(cat /usr/local/etc/pou/desktop 2>/dev/null || echo plasma)"

# ---------------------------------------------------------------------------
# Langues : code | classe login.conf | clavier console | clavier X
langue_info() {
  case "$1" in
    fr)   echo "pou_fr fr.kbd fr" ;;
    ptbr) echo "pou_ptbr br.kbd br" ;;
    pt)   echo "pou_pt pt.kbd pt" ;;
    it)   echo "pou_it it.kbd it" ;;
    es)   echo "pou_es es.kbd es" ;;
    pl)   echo "pou_pl pl.kbd pl" ;;
    de)   echo "pou_de de.kbd de" ;;
    ja)   echo "pou_ja jp.kbd jp" ;;
    en)   echo "pou_en us.kbd us" ;;
    *)    echo "pou_fr fr.kbd fr" ;;
  esac
}

# Disque qui porte le système Live (à exclure de la liste)
disque_live() {
  # la racine Live est montée sur le disque brut (voir pou_reroot) ou, à défaut, par étiquette
  r="$(mount -p 2>/dev/null | awk '$2 == "/" { sub("^/dev/", "", $1); print $1 }')"
  case "$r" in iso9660/*|gpt/*|label/*) r="$(glabel status 2>/dev/null | awk -v l="$r" '$1 == l { print $3 }')" ;; esac
  [ -n "$r" ] || r="$(glabel status 2>/dev/null | awk '/iso9660\/pouOS/ { print $3; exit }')"
  echo "$r" | sed -E 's/p[0-9]+$//; s/s[0-9]+[a-z]?$//'
}

lister_disques() {
  live="$(disque_live)"
  for d in $(sysctl -n kern.disks); do
    case "$d" in cd*) continue ;; esac
    [ "$d" = "$live" ] && continue
    taille="$(diskinfo "$d" 2>/dev/null | awk '{ printf "%.0f Go", $3 / 1000000000 }')"
    descr="$(geom disk list "$d" 2>/dev/null | awk -F': ' '/descr:/ { print $2; exit }')"
    printf '%s\n%s\n' "$d" "${descr:-Disque} — $taille"
  done
}

# Plus grand espace libre d'un disque GPT : "début taille" (secteurs)
espace_libre() {
  gpart show "$1" 2>/dev/null | awk '$3 == "-" && $4 == "free" && $2 > max { max = $2; deb = $1 } END { if (max) print deb, max }'
}

# ---------------------------------------------------------------------------
if [ "${1:-}" = "--lister-disques" ]; then
  live="$(disque_live)"
  for d in $(sysctl -n kern.disks); do
    case "$d" in cd*) continue ;; esac
    [ "$d" = "$live" ] && continue
    octets="$(diskinfo "$d" 2>/dev/null | awk '{ print $3 }')"
    [ -n "$octets" ] || continue
    descr="$(geom disk list "$d" 2>/dev/null | awk -F': ' '/descr:/ { print $2; exit }' | tr '|' '/')"
    libre=0
    l="$(espace_libre "$d")"
    if [ -n "$l" ]; then
      secteur="$(diskinfo "$d" | awk '{ print $2 }')"
      libre=$(( ${l#* } * secteur ))
    fi
    efi=0
    gpart show "$d" 2>/dev/null | awk '$4 == "efi"' | grep -q . && efi=1
    echo "$d|${descr:-Disque}|$octets|$libre|$efi"
  done
  exit 0
fi

[ "$(id -u)" = 0 ] || die "lancez avec doas."
[ -f /etc/diskless ] || die "ce programme s'exécute depuis pouOS Live."
: > "$LOG"
trap 'rc=$?; [ $rc -ne 0 ] && echo "ERREUR l'"'"'installation s'"'"'est arrêtée (code $rc). Journal : $LOG"; true' EXIT

if [ "$AUTO" = 1 ]; then
  [ -n "$CONF_AUTO" ] || die "fichier de configuration manquant."
  # shellcheck disable=SC1090
  . "$CONF_AUTO"
  : "${DISQUE:?}" "${METHODE:?}" "${LOGIN:?}" "${MOTDEPASSE:?}"
  NOM="${NOM:-$LOGIN}"; LANGUE="${LANGUE:-fr}"; MACHINE="${MACHINE:-pouos}"
  [ -n "${SYSTEME_FICHIERS:-}" ] && FS="$SYSTEME_FICHIERS"
  rm -f "$CONF_AUTO"      # contient le mot de passe
else
  dlg --msgbox "Bienvenue dans l'installation de pouOS.\n\nRien ne sera modifié sur vos disques avant l'écran Résumé." 9 60

  LANGUE="$(dlg --menu "Langue du système" 18 50 9 \
    fr "Français" ptbr "Português (Brasil)" pt "Português (Portugal)" \
    it "Italiano" es "Español" pl "Polski" de "Deutsch" ja "日本語" en "English")" || exit 1

  # Paires « étiquette / description » pour le menu
  set --
  while IFS= read -r tag && IFS= read -r item; do
    [ -n "$tag" ] && set -- "$@" "$tag" "$item"
  done <<EOF
$(lister_disques)
EOF
  [ $# -gt 0 ] || die "aucun disque disponible pour l'installation."
  DISQUE="$(dlg --menu "Où installer pouOS ?" 18 70 8 "$@")" || exit 1

  if [ -n "$(espace_libre "$DISQUE")" ] && gpart show "$DISQUE" >/dev/null 2>&1; then
    METHODE="$(dlg --menu "Méthode" 12 70 3 \
      cote "À côté du système existant (espace libre)" \
      effacer "Effacer tout le disque" \
      manuel "Manuel (éditeur de partitions)")" || exit 1
  else
    METHODE="$(dlg --menu "Méthode" 11 70 2 \
      effacer "Effacer tout le disque" \
      manuel "Manuel (éditeur de partitions)")" || exit 1
  fi

  NOM="$(dlg --inputbox "Votre nom complet" 8 50)" || exit 1
  LOGIN="$(dlg --inputbox "Nom d'utilisateur (minuscules, sans espace)" 8 50 \
    "$(echo "$NOM" | awk '{ print tolower($1) }' | tr -cd 'a-z0-9')")" || exit 1
  while :; do
    MOTDEPASSE="$(dlg --insecure --passwordbox "Mot de passe" 8 50)" || exit 1
    CONFIRM="$(dlg --insecure --passwordbox "Confirmez le mot de passe" 8 50)" || exit 1
    [ -n "$MOTDEPASSE" ] && [ "$MOTDEPASSE" = "$CONFIRM" ] && break
    dlg --msgbox "Les mots de passe sont vides ou différents." 6 50
  done
  MACHINE="$(dlg --inputbox "Nom de cet ordinateur" 8 50 "pouos-$LOGIN")" || exit 1
fi

echo "$LOGIN" | grep -Eq '^[a-z_][a-z0-9_-]{0,31}$' || die "nom d'utilisateur invalide : $LOGIN"
# shellcheck disable=SC2046
set -- $(langue_info "$LANGUE"); CLASSE="$1"; KBD="$2"; XKB="$3"

case "$METHODE" in
  effacer) RESUME="Le disque $DISQUE sera ENTIÈREMENT EFFACÉ." ;;
  cote)    RESUME="pouOS utilisera l'espace libre de $DISQUE. Les partitions existantes ne seront pas modifiées." ;;
  manuel)  RESUME="Vous choisirez les partitions dans l'éditeur." ;;
  *) die "méthode inconnue : $METHODE" ;;
esac
[ "$METHODE" = manuel ] || [ "$FS" = ufs ] || FS=zfs
if [ "$AUTO" = 0 ]; then
  dlg --yes-label "Installer" --no-label "Annuler" --yesno \
"Résumé\n\n$RESUME\n\nSystème de fichiers : $FS\nDémarrage : $DEMARRAGE\nUtilisateur : $LOGIN (administrateur)\nOrdinateur : $MACHINE\nLangue : $LANGUE\n\nChiffrement du disque : prévu pour la version 0.5." 18 70 || exit 1
fi

# ---------------------------------------------------------------------------
etape 5 "Partitionnement ($METHODE, $FS) de $DISQUE"
ESP_DEV=""
mkdir -p "$CIBLE"

preparer_racine() {
  # $1 = partition de la racine
  if [ "$FS" = zfs ]; then
    COMPAT=""; [ -f /usr/share/zfs/compatibility.d/openzfs-2.1-freebsd ] && COMPAT="-o compatibility=openzfs-2.1-freebsd"
    zpool create -f $COMPAT -o altroot="$CIBLE" -O compress=lz4 -O atime=off -m none pouOS "$1"
    # SSD/NVMe qui annonce TRIM : TRIM automatique de ZFS (performances constantes dans le temps) ; rien sur un disque dur
    [ "$(/usr/local/libexec/pou-stockage "$DISQUE" 2>/dev/null | awk '{print $2}')" = oui ] && zpool set autotrim=on pouOS
    zfs create -o mountpoint=none pouOS/ROOT
    zfs create -o mountpoint=/ pouOS/ROOT/default
    zfs create -o mountpoint=/home pouOS/home
    zfs create -o mountpoint=/tmp -o exec=on -o setuid=off pouOS/tmp
    zfs create -o mountpoint=/var -o canmount=off pouOS/var
    zfs create pouOS/var/log
    zfs create pouOS/var/tmp
    zpool set bootfs=pouOS/ROOT/default pouOS
    chmod 1777 "$CIBLE/tmp"
  else
    # TRIM seulement si le disque l'annonce (SSD, NVMe) ; disque dur ou support sans TRIM : désactivé
    OPT_TRIM=""; [ "$(/usr/local/libexec/pou-stockage "$DISQUE" 2>/dev/null | awk '{print $2}')" = oui ] && OPT_TRIM="-t"
    echo "stockage $DISQUE : $(/usr/local/libexec/pou-stockage "$DISQUE" 2>/dev/null) ; newfs ${OPT_TRIM:-sans TRIM}" >>"$LOG"
    newfs -U $OPT_TRIM -L pouOS "$1" >>"$LOG" 2>&1
    mount "$1" "$CIBLE"
  fi
}

# Libère un disque avant de le repartitionner : démonte ce que le Live a monté tout seul (automount),
# exporte les pools ZFS, arrête le swap, efface les tables. Sans cela « gpart create » échoue
# (« File exists » / « Device busy ») dès qu'un ancien système ou une ancienne tentative s'y trouve.
liberer_disque() {
  d="$1"
  # systèmes de fichiers montés sur ce disque (du plus profond au plus haut)
  for m in $(mount -p | awk -v d="/dev/$d" 'index($1, d) == 1 || index($1, "/dev/gpt/pou-") == 1 {print $2}' | sort -r); do
    case "$m" in /|/dev|/tmp|/var|/etc|/home) continue ;; esac
    umount -f "$m" >/dev/null 2>&1 || true
  done
  umount -f "$CIBLE/boot/efi" >/dev/null 2>&1 || true
  umount -f "$CIBLE" >/dev/null 2>&1 || true
  # pools ZFS qui se trouvent sur ce disque
  # (ne charge pas le module ZFS pour rien : seulement si un pool est déjà actif)
  for p in $(kldstat -qm zfs 2>/dev/null && zpool list -H -o name 2>/dev/null); do
    if zpool status "$p" 2>/dev/null | grep -q "${d}p"; then zpool export -f "$p" >/dev/null 2>&1 || true; fi
  done
  # swap sur ce disque
  for sw in $(swapinfo 2>/dev/null | awk -v d="$d" 'index($1, "/dev/" d) == 1 {print $1}'); do swapoff "$sw" >/dev/null 2>&1 || true; done
  # efface les tables (plusieurs essais : GEOM peut mettre un instant à relâcher les partitions)
  i=0
  while [ $i -lt 5 ]; do
    gpart destroy -F "$d" >/dev/null 2>&1 && break
    sleep 1; i=$((i + 1))
  done
  # étiquettes et restes de tables (début et fin du disque)
  gpart show "$d" >/dev/null 2>&1 && gpart destroy -F "$d" >/dev/null 2>&1 || true
  dd if=/dev/zero of="/dev/$d" bs=1m count=4 >/dev/null 2>&1 || true
  sz=$(diskinfo "$d" | awk '{print $3}')
  [ -n "$sz" ] && dd if=/dev/zero of="/dev/$d" bs=1m seek=$(( sz / 1048576 - 4 )) count=4 >/dev/null 2>&1 || true
  sleep 1
}

case "$METHODE" in
  effacer)
    MEM_GO=$(( $(sysctl -n hw.physmem) / 1073741824 ))
    SWAP=${SWAP_GO:-$(( MEM_GO < 2 ? 2 : (MEM_GO > 8 ? 8 : MEM_GO) ))}
    liberer_disque "$DISQUE"
    gpart create -s gpt "$DISQUE" >>"$LOG" 2>&1 || die "impossible de créer la table de partitions sur $DISQUE (disque occupé ?)."
    # Beaucoup de BIOS (Dell, HP, Lenovo…) ne démarrent un disque GPT que si l'entrée du MBR protecteur est « active »
    gpart set -a active "$DISQUE" >>"$LOG" 2>&1 || true
    P_EFI=$(ajout -a 4k -s 260m -t efi -l pou-efi "$DISQUE")
    ajout -a 4k -s 512k -t freebsd-boot -l pou-boot "$DISQUE" >/dev/null
    ajout -a 1m -s "${SWAP}g" -t freebsd-swap -l pou-swap "$DISQUE" >/dev/null
    if [ "$FS" = zfs ]; then
      P_RACINE=$(ajout -a 1m -t freebsd-zfs -l pou-racine "$DISQUE")
      gpart bootcode -b /boot/pmbr -p /boot/gptzfsboot -i 2 "$DISQUE"
    else
      P_RACINE=$(ajout -a 1m -t freebsd-ufs -l pou-racine "$DISQUE")
      gpart bootcode -b /boot/pmbr -p /boot/gptboot -i 2 "$DISQUE"
    fi
    [ -n "$P_EFI" ] && [ -n "$P_RACINE" ] || die "création des partitions impossible sur $DISQUE."
    # Code de démarrage BIOS vérifié
    gpart show "$DISQUE" | grep -q freebsd-boot || die "partition de démarrage BIOS absente sur $DISQUE."
    ESP_DEV="/dev/$P_EFI"
    ESP_FSTAB=/dev/gpt/pou-efi
    newfs_msdos -F 32 -c 1 -L POUOS "$ESP_DEV" >>"$LOG" 2>&1
    preparer_racine "/dev/$P_RACINE"
    ;;
  cote)
    LIBRE="$(espace_libre "$DISQUE")"
    [ -n "$LIBRE" ] || die "pas d'espace libre sur $DISQUE."
    DEBUT="${LIBRE% *}"; TAILLE="${LIBRE#* }"
    SECTEUR="$(diskinfo "$DISQUE" | awk '{ print $2 }')"
    [ $(( TAILLE * SECTEUR / 1073741824 )) -ge 20 ] \
      || die "il faut au moins 20 Go d'espace libre. Réduisez d'abord la partition dans Windows (Gestion des disques)."
    SCHEMA="$(gpart show "$DISQUE" 2>/dev/null | awk 'NR == 1 { print $5 }')"
    if [ "$SCHEMA" = MBR ]; then
      # Disque MBR (Windows ou Linux installés en BIOS) : tranche FreeBSD + étiquette BSD, gestionnaire de démarrage
      # boot0 dans le MBR (menu F1 Windows / F2 pouOS au démarrage), boot1/boot2 dans la tranche. UFS (ZFS : GPT).
      [ "$(gpart show "$DISQUE" | awk '$3 ~ /^[0-9]+$/' | wc -l)" -lt 4 ] \
        || die "le disque $DISQUE a déjà 4 partitions principales (maximum MBR) : libérez-en une, ou utilisez la méthode manuelle."
      FS=ufs; MBR=1
      TRANCHE=$(ajout -a 1m -b "$DEBUT" -s "$TAILLE" -t freebsd "$DISQUE")
      [ -n "$TRANCHE" ] || die "création de la partition impossible sur $DISQUE."
      gpart create -s BSD "$TRANCHE" >>"$LOG" 2>&1 || die "étiquette BSD impossible sur $TRANCHE."
      P_RACINE=$(ajout -t freebsd-ufs "$TRANCHE")
      [ -n "$P_RACINE" ] || die "création de la partition impossible sur $TRANCHE."
      gpart bootcode -b /boot/boot "$TRANCHE" >>"$LOG" 2>&1 || die "code de démarrage impossible sur $TRANCHE."
      gpart bootcode -b /boot/boot0 "$DISQUE" >>"$LOG" 2>&1 || die "gestionnaire de démarrage impossible sur $DISQUE."
      # menu 5 s (F1 l'autre système, F2 pouOS) ; pouOS par défaut, puis le dernier choix est gardé
      boot0cfg -s "${TRANCHE##*s}" -t 91 -o update "$DISQUE" >>"$LOG" 2>&1 || boot0cfg -t 91 -o update "$DISQUE" >>"$LOG" 2>&1 || true
      log "MBR : tranche $TRANCHE, racine $P_RACINE, menu de démarrage boot0"
      preparer_racine "/dev/$P_RACINE"
    else
      ESP_IDX="$(gpart show "$DISQUE" | awk '$4 == "efi" { print $3; exit }')"
      if [ -n "$ESP_IDX" ]; then
        ESP_DEV="/dev/${DISQUE}p${ESP_IDX}"
        ESP_FSTAB="$(gptid "${DISQUE}p${ESP_IDX}")"
      else
        log "GPT sans partition EFI : démarrage BIOS seulement"
      fi
      # Démarrage BIOS du disque GPT : partition freebsd-boot (gptboot) ; le code du MBR n'est écrit que s'il est vide
      # (jamais par-dessus GRUB ou un autre chargeur, qui gardent la main et peuvent lister pouOS)
      if ! gpart show "$DISQUE" | awk '$4 == "freebsd-boot"' | grep -q .; then
        ajout -a 4k -s 512k -t freebsd-boot -l pou-boot "$DISQUE" >/dev/null || true
        LIBRE="$(espace_libre "$DISQUE")"; DEBUT="${LIBRE% *}"; TAILLE="${LIBRE#* }"
      fi
      BIDX="$(gpart show "$DISQUE" | awk '$4 == "freebsd-boot" { print $3; exit }')"
      if [ -n "$BIDX" ]; then
        if [ "$(dd if="/dev/$DISQUE" bs=440 count=1 2>/dev/null | od -An -tx1 | tr -d ' \n' | tr -d 0)" = "" ]; then
          gpart bootcode -b /boot/pmbr "$DISQUE" >>"$LOG" 2>&1 || true
          gpart set -a active "$DISQUE" >>"$LOG" 2>&1 || true
        fi
      fi
      if [ "$FS" = zfs ]; then
        P_RACINE=$(ajout -a 1m -b "$DEBUT" -s "$TAILLE" -t freebsd-zfs -l pou-racine "$DISQUE")
        [ -n "$BIDX" ] && gpart bootcode -p /boot/gptzfsboot -i "$BIDX" "$DISQUE" >>"$LOG" 2>&1 || true
      else
        P_RACINE=$(ajout -a 1m -b "$DEBUT" -s "$TAILLE" -t freebsd-ufs -l pou-racine "$DISQUE")
        [ -n "$BIDX" ] && gpart bootcode -p /boot/gptboot -i "$BIDX" "$DISQUE" >>"$LOG" 2>&1 || true
      fi
      [ -n "$P_RACINE" ] || die "création de la partition impossible sur $DISQUE."
      preparer_racine "/dev/$P_RACINE"
    fi
    ;;
  manuel)
    export BSDINSTALL_CHROOT="$CIBLE" BSDINSTALL_TMPETC=/tmp/bsdinstall_etc
    mkdir -p "$BSDINSTALL_TMPETC"
    # Utilitaire de disque pouOS (installateur graphique) : partitions déjà créées et formatées, fstab écrit.
    # Sinon (installation en mode texte), l'éditeur de partitions de FreeBSD comme avant.
    if [ -s /tmp/pou-disques-pret ] && [ -s "$BSDINSTALL_TMPETC/fstab" ]; then
      DISQUE="$(head -n 1 /tmp/pou-disques-pret)"
      log "partitions préparées par l'Utilitaire de disque ($DISQUE)"
    else
      bsdinstall partedit || exit 1
    fi
    bsdinstall mount || die "montage des partitions impossible."
    FS=manuel
    ;;
esac

# ---------------------------------------------------------------------------
etape 10 "Copie du système (plusieurs minutes)"
mkdir -p "$SRC"
mount -t nullfs -o ro / "$SRC"
# Progression : taille copiée par rapport à la taille du système (mesurée au build)
TOTAL_KO="$(cat /usr/local/etc/pou/taille-systeme 2>/dev/null || echo 0)"
(
  while sleep 5; do
    [ -f /tmp/pou-copie-finie ] && break
    [ "$TOTAL_KO" -gt 0 ] || continue
    # df est instantané ; du parcourt des centaines de milliers de fichiers toutes les 5 s et ralentit la copie
    if [ "$FS" = zfs ]; then fait=$(( $(zfs get -Hp -o value logicalused pouOS/ROOT/default 2>/dev/null || echo 0) / 1024 ))
    else fait=$(df -k "$CIBLE" 2>/dev/null | awk 'NR==2 { print $3 }'); fi
    p=$(( 10 + 75 * fait / TOTAL_KO ))
    [ "$p" -gt 85 ] && p=85
    [ -f /tmp/pou-copie-finie ] || echo "POURCENT $p Copie du système"
  done
) &
rm -f /tmp/pou-copie-finie
tar -C "$SRC" -cf - \
  --exclude ./conf --exclude ./etc/diskless --exclude ./home/pou \
  ./boot ./etc ./bin ./sbin ./lib ./libexec ./rescue ./root ./usr/local/etc ./usr/share/zoneinfo | tar -C "$CIBLE" -xpf - 2>>"$LOG"
touch /tmp/pou-copie-finie
umount "$SRC"
# Points de montage exclus de la copie (contenus non copiés), indispensables
# au démarrage : sans /dev, le noyau ne peut pas monter devfs.
mkdir -p "$CIBLE/dev" "$CIBLE/tmp" "$CIBLE/proc" "$CIBLE/mnt" "$CIBLE/media"
chmod 0555 "$CIBLE/dev" "$CIBLE/proc"
chmod 1777 "$CIBLE/tmp"

# ---------------------------------------------------------------------------
etape 87 "Configuration du système installé"
R="$CIBLE"

# fstab
case "$FS" in
  zfs) : > "$R/etc/fstab" ;;
  ufs) if [ -n "${MBR:-}" ]; then echo "/dev/ufs/pouOS / ufs rw 1 1" > "$R/etc/fstab"   # tranche MBR : étiquette UFS
       else echo "/dev/gpt/pou-racine / ufs rw 1 1" > "$R/etc/fstab"; fi ;;  # étiquette créée par pouOS
  manuel) cp /tmp/bsdinstall_etc/fstab "$R/etc/fstab" ;;
esac
[ "$METHODE" = effacer ] && echo "/dev/gpt/pou-swap none swap sw 0 0" >> "$R/etc/fstab"
# Partition EFI : identifiant stable, sans vérification au démarrage
# (une partition EFI partagée avec Windows est souvent marquée « sale »).
# « failok » : si la partition EFI est introuvable, le démarrage continue au lieu de tomber en mode mono-utilisateur
[ -n "$ESP_DEV" ] && echo "${ESP_FSTAB:-$ESP_DEV} /boot/efi msdosfs rw,failok 0 0" >> "$R/etc/fstab"
echo "tmpfs /tmp tmpfs rw,mode=1777 0 0" >> "$R/etc/fstab"
[ "$FS" = zfs ] && sed -i '' '/^tmpfs \/tmp/d' "$R/etc/fstab"

# rc.conf : sortie du mode Live
sed -i '' -e '/^root_rw_mount=/d' -e '/^entropy_boot_file=/d' "$R/etc/rc.conf"
sysrc -f "$R/etc/rc.conf" hostname="$MACHINE" keymap="$KBD" >/dev/null
[ "$FS" = zfs ] && sysrc -f "$R/etc/rc.conf" zfs_enable=YES >/dev/null
# Étiquettes GPT (/dev/gpt/pou-*) : avec les « diskid » actifs, GEOM place la table de partitions sous l'identifiant du disque
# et ne crée plus /dev/gpt/* (constaté avec une racine ZFS : swap et EFI introuvables, démarrage en mode mono-utilisateur).
echo 'kern.geom.label.disk_ident.enable="0"' >> "$R/boot/loader.conf"
if [ "$FS" = zfs ]; then
  echo 'zfs_load="YES"' >> "$R/boot/loader.conf"
  # Cache ZFS limité au quart de la mémoire : le bureau reste fluide
  ARC=$(( $(sysctl -n hw.physmem) / 4 ))
  echo "vfs.zfs.arc_max=\"$ARC\"" >> "$R/boot/loader.conf"
fi

# Clavier graphique
mkdir -p "$R/etc/X11/xorg.conf.d"
printf 'Section "InputClass"\n  Identifier "pouOS clavier"\n  MatchIsKeyboard "on"\n  Option "XkbLayout" "%s"\nEndSection\n' "$XKB" \
  > "$R/etc/X11/xorg.conf.d/10-pou-clavier.conf"

# Bases des comptes et des classes de langue (absentes de l'image Live)
pwd_mkdb -d "$R/etc" -p "$R/etc/master.passwd"
cap_mkdb "$R/etc/login.conf"

# Utilisateurs : retrait du compte Live, création de l'administrateur
pw -R "$R" userdel pou -r 2>/dev/null || true
echo "$MOTDEPASSE" | pw -R "$R" useradd "$LOGIN" -m -c "$NOM" -G wheel,video,operator \
  -L "$CLASSE" -s /bin/sh -h 0
pw -R "$R" usermod root -h - </dev/null   # root verrouillé : administration via doas
chroot "$R" su "$LOGIN" -c "HOME=/home/$LOGIN xdg-user-dirs-update" >/dev/null 2>&1 || true

# Élévation de privilèges : plus de « nopass »
sed -i '' '/^permit nopass pou/d' "$R/usr/local/etc/doas.conf"

# Fuseau horaire
if [ -n "${FUSEAU:-}" ] && [ -f "/usr/share/zoneinfo/$FUSEAU" ]; then
  tzsetup -s -C "$R" "$FUSEAU" >>"$LOG" 2>&1 || cp "/usr/share/zoneinfo/$FUSEAU" "$R/etc/localtime"
fi

# Connexion graphique : mot de passe, ou connexion automatique si demandée
if [ "$BUREAU" = plasma ]; then
  if [ "${CONNEXION_AUTO:-non}" = oui ]; then
    printf '[Autologin]\nUser=%s\nSession=plasmax11\n\n[General]\nGreeterEnvironment=QT_QUICK_BACKEND=software\n\n[Theme]\nCurrent=breeze\n' "$LOGIN" > "$R/usr/local/etc/sddm.conf"
  else
    printf '[General]\nGreeterEnvironment=QT_QUICK_BACKEND=software\n\n[Theme]\nCurrent=breeze\n' > "$R/usr/local/etc/sddm.conf"
  fi
else
  if [ "${CONNEXION_AUTO:-non}" = oui ]; then
    sed -i '' "s/^autologin-user=.*/autologin-user=$LOGIN/" "$R/usr/local/etc/lightdm/lightdm.conf"
  else
    sed -i '' '/^autologin-/d' "$R/usr/local/etc/lightdm/lightdm.conf"
  fi
fi

# Langue du menu de démarrage (menu texte BIOS ; le menu graphique a la sienne)
mkdir -p "$R/boot/loader.conf.d"
printf 'pou.lang="%s"\n' "$LANGUE" > "$R/boot/loader.conf.d/pou-langue.conf"

# Support externe (clé USB, carte SD, disque USB) : le système doit démarrer sur n'importe quel PC et n'importe quel port.
# Racine par étiquette (déjà), attente du support USB/SD au montage de la racine, pilote des lecteurs de cartes Realtek.
TYPE_CIBLE=$(/usr/local/libexec/pou-stockage "$DISQUE" 2>/dev/null | awk '{print $1}')
case "$TYPE_CIBLE" in
usb|sd)
  {
    echo '# pouOS : installé sur un support amovible'
    echo 'vfs.mountroot.timeout="30"'
    echo 'hw.usb.no_shutdown_wait="1"'
    [ -f "$R/boot/kernel/rtsx.ko" ] && echo 'rtsx_load="YES"'
    [ -f "$R/boot/kernel/mmcsd.ko" ] && echo 'mmcsd_load="YES"'
  } > "$R/boot/loader.conf.d/pou-amovible.conf"
  log "installation sur support amovible ($TYPE_CIBLE) : démarrage portable"
  EXTERNE=1 ;;
*) EXTERNE= ;;
esac

# L'assistant d'accueil du Live ne s'affiche pas sur le système installé
rm -f "$R/usr/local/etc/xdg/autostart/pouos-assistant.desktop"

# ---------------------------------------------------------------------------
if [ "$METHODE" = manuel ]; then
  # bsdinstall copie le chargeur EFI et le code de démarrage BIOS
  bsdinstall bootconfig >>"$LOG" 2>&1 || log "avertissement : bootconfig a échoué"
  # BIOS : code de démarrage GPT présent et entrée du MBR protecteur active (sinon certains BIOS ignorent le disque)
  if [ "$(gpart show "$DISQUE" 2>/dev/null | awk 'NR == 1 { print $5 }')" = GPT ]; then
    BIDX="$(gpart show "$DISQUE" | awk '$4 == "freebsd-boot" { print $3; exit }')"
    if [ -n "$BIDX" ]; then
      if grep -q ' / zfs' "$R/etc/fstab" 2>/dev/null || [ "$(zpool list -H -o name 2>/dev/null | grep -c pouOS)" -gt 0 ]; then
        gpart bootcode -b /boot/pmbr -p /boot/gptzfsboot -i "$BIDX" "$DISQUE" >>"$LOG" 2>&1 || true
      else
        gpart bootcode -b /boot/pmbr -p /boot/gptboot -i "$BIDX" "$DISQUE" >>"$LOG" 2>&1 || true
      fi
    fi
    gpart set -a active "$DISQUE" >>"$LOG" 2>&1 || true
  fi
fi
# Marque lue par le menu de démarrage du support Live : « Démarrer pouOS installé sur ce PC »
echo "pouOS $(date +%Y-%m-%d) $(uname -m)" > "$R/etc/pou-installe"

# i386 : FreeBSD ne fournit pas de chargeur EFI, le démarrage se fait par le BIOS (gptboot/gptzfsboot, installés plus haut)
if [ -n "$ESP_DEV" ] && [ -f "$R/boot/loader.efi" ]; then
  etape 93 "Démarrage UEFI"
  mkdir -p "$R/boot/efi"
  mount -t msdosfs "$ESP_DEV" "$R/boot/efi"
  mkdir -p "$R/boot/efi/EFI/pouOS"
  cp "$R/boot/loader.efi" "$R/boot/efi/EFI/pouOS/loader.efi"
  cp "$R/boot/loader-texte.efi" "$R/boot/efi/EFI/pouOS/loader-texte.efi" 2>/dev/null
  # Menu graphique pouOS (souris, clavier, langue) ; il liste aussi Windows
  EFIGEN=/tmp/pou-efi.$$; rm -rf "$EFIGEN"; mkdir -p "$EFIGEN/EFI"
  E=/usr/local/share/pou/efi
  EFIMENU="$R/boot/efi/EFI/pouOS/loader.efi"
  if [ -f "$E/refind/refind_x64.efi" ] && /usr/local/bin/python3.12 "$E/refind-conf.py" \
       "$E/refind/refind_x64.efi" "$EFIGEN/EFI" installe "$LANGUE" >>"$LOG" 2>&1; then
    mkdir -p "$R/boot/efi/EFI/pouOS/theme"
    cp -R "$E"/icons/. "$R/boot/efi/EFI/pouOS/theme/"
    rm -rf "$R/boot/efi/EFI/pouOS/lang"
    cp -R "$EFIGEN/EFI/pouOS/lang" "$R/boot/efi/EFI/pouOS/"
    EFIMENU="$R/boot/efi/EFI/pouOS/lang/$LANGUE/refind_x64.efi"
  else
    log "avertissement : menu graphique non installé (menu texte utilisé)"
  fi
  # Chemin de secours EFI/BOOT/BOOTX64.EFI : le disque démarre sur n'importe quel PC, même sans entrée dans la mémoire
  # du micrologiciel (cas fréquent) ; avec « côte à côte », on n'écrase jamais le chargeur d'un autre système.
  mkdir -p "$R/boot/efi/EFI/BOOT"
  if [ "$METHODE" = effacer ] || [ ! -f "$R/boot/efi/EFI/BOOT/BOOTX64.EFI" ]; then
    if [ -f "$EFIGEN/EFI/BOOT/BOOTX64.EFI" ]; then
      cp "$EFIGEN/EFI/BOOT/BOOTX64.EFI" "$R/boot/efi/EFI/BOOT/BOOTX64.EFI" \
        && cp "$EFIGEN/EFI/BOOT/refind.conf" "$R/boot/efi/EFI/BOOT/" 2>/dev/null
    else
      cp "$R/boot/loader.efi" "$R/boot/efi/EFI/BOOT/BOOTX64.EFI"
    fi
  fi
  rm -rf "$EFIGEN"
  # Entrée UEFI « pouOS » mise en première position (essayée aussi si l'installation tourne en mode BIOS : sans effet, sans erreur)
  # Support externe : on ne touche pas à l'ordre de démarrage du PC (le chemin EFI/BOOT de secours suffit ;
  # le PC redémarre normalement quand le support n'est pas branché).
  if [ -z "$EXTERNE" ] && efibootmgr >/dev/null 2>&1; then
    efibootmgr --create --activate --label "pouOS" --loader "$EFIMENU" >>"$LOG" 2>&1 \
      || log "avertissement : entrée UEFI non créée (le chemin de secours reste utilisable)"
    NUM=$(efibootmgr 2>/dev/null | awk '/pouOS/ { sub(/^Boot/, "", $1); sub(/\*$/, "", $1); print $1; exit }')
    if [ -n "$NUM" ]; then
      efibootmgr -a -b "$NUM" >>"$LOG" 2>&1 || true
      AUTRES=$(efibootmgr 2>/dev/null | awk '/^BootOrder/ { print $2 }' | tr ',' '\n' | grep -v "^$NUM$" | paste -sd, -)
      efibootmgr -o "${NUM}${AUTRES:+,$AUTRES}" >>"$LOG" 2>&1 || true
    fi
  fi
  # Vérification : sans ces fichiers le disque ne démarrerait pas
  [ -s "$R/boot/efi/EFI/BOOT/BOOTX64.EFI" ] && [ -s "$R/boot/efi/EFI/pouOS/loader.efi" ] \
    || die "le chargeur EFI n'a pas été écrit sur la partition EFI ($ESP_DEV)."
  sync
  # Nom « pouOS » et icône pouOS (piolho) du disque, visibles dans Windows, macOS et Linux
  V=/usr/local/share/pou/volume/disque
  if [ "$METHODE" = effacer ] && [ -d "$V" ]; then
    cp -p "$V"/.VolumeIcon.* "$V"/pouos.ico "$V"/autorun.inf "$R/boot/efi/" 2>/dev/null || true
  fi
  umount "$R/boot/efi"
fi
[ -d /usr/local/share/pou/volume/disque ] && cp -p /usr/local/share/pou/volume/disque/.VolumeIcon.* "$R/" 2>/dev/null || true

# ---------------------------------------------------------------------------
etape 97 "Finalisation"
if [ "$FS" = zfs ]; then
  zfs snapshot pouOS/ROOT/default@installation
  zfs umount -a
  zpool export pouOS
else
  # Démonte du plus profond au plus haut
  for m in $(mount -p | awk -v c="$CIBLE" '$2 == c || index($2, c "/") == 1 { print $2 }' | sort -r); do
    umount "$m"
  done
fi

if [ "$AUTO" = 0 ]; then
  dlg --yes-label "Redémarrer" --no-label "Plus tard" --yesno \
    "pouOS est installé.\n\nRetirez la clé ou le disque Live, puis redémarrez." 9 60 && shutdown -r now
fi
etape 100 "Installation terminée"
exit 0

# Exemple de fichier pour --auto :
#   DISQUE=nvd0
#   METHODE=effacer
#   NOM="Marie Dupont"
#   LOGIN=marie
#   MOTDEPASSE='…'
#   LANGUE=fr          # fr ptbr pt it es pl de ja en
#   MACHINE=pouos-marie
#   SYSTEME_FICHIERS=zfs   # zfs ou ufs (défaut : selon la mémoire)
#   SWAP_GO=4              # méthode « effacer » (défaut : selon la mémoire)
#   FUSEAU=America/Sao_Paulo
#   CONNEXION_AUTO=non     # oui : ouverture de session sans mot de passe
#                                                
