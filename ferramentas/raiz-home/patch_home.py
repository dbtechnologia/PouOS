import sys
p = sys.argv[1]
s = open(p).read()
def R(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)

R("""#   demarrer | stopper        (rc.d) montage au démarrage / démontage à l'arrêt
""", """#   demarrer | stopper        (rc.d) montage au démarrage / démontage à l'arrêt
#   brancher | debrancher     (devd) disque POUHOME branché / retiré à chaud
# Un SEUL dossier sur le volume ($PT/home), commun aux éditions 32 et 64 bits, quels que soient le nom du compte
# et son numéro (UID) : cloner ou copier depuis l'une ou l'autre édition fusionne dans ce dossier, sans doublon.
# Disque absent : le dossier personnel local est utilisé normalement ; ce qui y a été créé ou modifié pendant
# l'absence est reporté sur le disque à la reconnexion (fichiers plus récents que le dernier débranchement).
""")
R("""MARQ=$PT/.pouos-home
""", """MARQ=$PT/.pouos-home
COMMUN=home                           # dossier unique sur le volume
REPERE=.pouos-home-sync               # repère (dans le dossier local) du dernier débranchement
""")
R("""  if [ -f "$CONF" ]; then
    v=$(awk -v l="$l" '$2==l{print $1; exit}' "$CONF"); [ -n "$v" ] && [ -d "$PT/$v" ] && { echo "$v"; return; }
  fi
  [ -f "$MARQ" ] && grep -q '^auto=oui' "$MARQ" || return 0
  [ -d "$PT/$l" ] && grep -q "^compte=$l\\$" "$MARQ" && { echo "$l"; return; }
  if [ -f /etc/diskless ] && [ "$l" = pou ]; then
    # Live : le compte « pou » reçoit le dossier du volume, sauf si ce compte existe aussi ici (il le prend lui-même)
    v=$(awk -F= '$1=="compte"{print $2; exit}' "$MARQ")
    [ -n "$v" ] && [ -d "$PT/$v" ] && ! pw usershow "$v" >/dev/null 2>&1 && echo "$v"
  fi
}""", """  [ -d "$PT/$COMMUN" ] || return 0
  [ -f "$CONF" ] && awk -v l="$l" '$2==l{f=1} END{exit !f}' "$CONF" && { echo "$COMMUN"; return; }
  [ -f "$MARQ" ] && grep -q '^auto=oui' "$MARQ" || return 0
  grep -q "^compte=$l\\$" "$MARQ" && { echo "$COMMUN"; return; }
  # aucun compte local ne porte un nom connu du volume : le premier compte utilisateur (ou « pou » en Live)
  # reçoit le dossier commun — même dossier en 32 et 64 bits, même si les noms diffèrent
  for c in $(awk -F= '$1=="compte"{print $2}' "$MARQ"); do pw usershow "$c" >/dev/null 2>&1 && return 0; done
  if [ -f /etc/diskless ]; then [ "$l" = pou ] && echo "$COMMUN"; return 0; fi
  p=$(awk -F: '$3>=1000 && $3<60000 && $7!~/nologin/{print $1; exit}' /etc/passwd)
  [ "$l" = "$p" ] && echo "$COMMUN"
}
migrer() {   # ancien format (un dossier par nom de compte) -> dossier commun unique, fusionné sans doublon
  volume_monte || return 0
  for c in $( [ -f "$MARQ" ] && awk -F= '$1=="compte"{print $2}' "$MARQ"); do
    case "$c" in ''|*/*|*..*|"$COMMUN") continue ;; esac
    [ -d "$PT/$c" ] && [ ! -L "$PT/$c" ] || continue
    if [ ! -d "$PT/$COMMUN" ]; then mv "$PT/$c" "$PT/$COMMUN"
    else
      # fusion : chaque fichier déplacé une seule fois vers le dossier commun (le plus récent l'emporte)
      rsync -aHX --update --remove-source-files "$PT/$c/" "$PT/$COMMUN/" >/dev/null 2>&1 && \\
        find "$PT/$c" -depth -type d -empty -delete 2>/dev/null
      [ -d "$PT/$c" ] && mv "$PT/$c" "$PT/.ancien-$c-$(date +%s)"
    fi
    ln -sfn "$COMMUN" "$PT/$c"
  done
  [ -d "$PT/$COMMUN" ] && chmod 700 "$PT/$COMMUN"
  return 0
}
proprietaire() {   # $1 dossier, $2 uid, $3 gid : réaligne seulement ce qui n'appartient pas déjà au compte
  find "$1" \\( ! -user "$2" -o ! -group "$3" \\) -exec chown -h "$2:$3" {} + 2>/dev/null
}
reporter_local() {   # $1 dossier local (non recouvert) : ce qui a changé hors disque est reporté sur le volume
  h=$1; [ -f "$h/$REPERE" ] || return 0
  ( cd "$h" && find . -newer "$REPERE" \\( -type f -o -type l \\) ! -path './.cache/*' ! -path './.local/share/Trash/*' \\
      ! -name "$REPERE" -print ) > /tmp/.pou-home-liste.$$ 2>/dev/null
  [ -s /tmp/.pou-home-liste.$$ ] && rsync -aHX --update --files-from=/tmp/.pou-home-liste.$$ "$h/" "$PT/$COMMUN/" >/dev/null 2>&1
  rm -f /tmp/.pou-home-liste.$$
}
recouvert() { mount -p | awk -v h="$1" '$2==h && $3=="nullfs"{f=1} END{exit !f}'; }
liberer() {   # démonte tous les dossiers recouverts puis le volume ; marque le moment dans chaque dossier local
  mount -p | awk -v p="$PT/" '$3=="nullfs" && index($1,p)==1{print $2}' | while read -r h; do
    umount "$h" 2>/dev/null || umount -f "$h" 2>/dev/null
    recouvert "$h" || { touch "$h/$REPERE" 2>/dev/null; chown "$(stat -f %u:%g "$h")" "$h/$REPERE" 2>/dev/null; }
  done
  volume_monte && { umount "$PT" 2>/dev/null || umount -f "$PT" 2>/dev/null; }
  return 0
}
signaler() {   # $1 compte, $2 branche|retire : notification dans la session graphique ouverte du compte
  l=$1; u=$(uid_de "$l"); [ -n "$u" ] || return 0
  pgrep -u "$u" plasmashell >/dev/null 2>&1 || pgrep -u "$u" xfce4-session >/dev/null 2>&1 || return 0
  case "$(cat /var/db/pou/langue 2>/dev/null || kenv -q pou.lang)" in
    ptbr) m1="Pasta pessoal do disco externo conectada"; m2="Disco externo removido: pasta pessoal local em uso" ;;
    pt) m1="Pasta pessoal do disco externo ligada"; m2="Disco externo retirado: pasta pessoal local em uso" ;;
    es) m1="Carpeta personal del disco externo conectada"; m2="Disco externo retirado: se usa la carpeta personal local" ;;
    it) m1="Cartella home del disco esterno collegata"; m2="Disco esterno rimosso: in uso la cartella home locale" ;;
    de) m1="Persönlicher Ordner des externen Laufwerks verbunden"; m2="Externes Laufwerk entfernt: lokaler persönlicher Ordner aktiv" ;;
    pl) m1="Podłączono folder domowy z dysku zewnętrznego"; m2="Odłączono dysk zewnętrzny: używany jest lokalny folder domowy" ;;
    ja) m1="外部ディスクのホームフォルダを接続しました"; m2="外部ディスクが取り外されました:ローカルのホームフォルダを使用中" ;;
    en) m1="Home folder on the external disk connected"; m2="External disk removed: using the local home folder" ;;
    *) m1="Dossier personnel du disque externe branché"; m2="Disque externe retiré : dossier personnel local utilisé" ;;
  esac
  [ "$2" = branche ] && m=$m1 || m=$m2
  b="unix:path=/var/run/user/$u/bus"
  [ -S "/var/run/user/$u/bus" ] || b=$(ls /tmp/dbus-* 2>/dev/null | head -1 | sed 's/^/unix:path=/')
  su -m "$l" -c "DBUS_SESSION_BUS_ADDRESS='$b' DISPLAY=:0 notify-send -a pouOS -i drive-removable-media-usb pouOS '$m'" >/dev/null 2>&1 &
  return 0
}""")
R("""  mount -p | awk -v h="$h" '$2==h && $3=="nullfs"{f=1} END{exit !f}' && return 0
  mkdir -p "$h"
  # même compte, numéro différent selon l'installation : on réaligne une fois le propriétaire
  [ "$(stat -f %u "$PT/$v")" = "$u" ] || chown -R "$u:$g" "$PT/$v"
  mount_nullfs "$PT/$v" "$h"
}""", """  recouvert "$h" && return 0
  mkdir -p "$h"
  reporter_local "$h"
  # même dossier pour des comptes de noms ou de numéros différents (32/64 bits) : propriétaire réaligné
  proprietaire "$PT/$v" "$u" "$g"
  mount_nullfs "$PT/$v" "$h"
}""")
R("""copier_home() {   # $1 = compte local appelant
  l=$1; h=$(home_de "$l"); [ -d "$h" ] || erreur "dossier personnel introuvable"
  mkdir -p "$PT/$l"
  rsync -aHX --numeric-ids --exclude=.cache/ --exclude=.local/share/Trash/ "$h/" "$PT/$l/" >/dev/null 2>&1
  r=$?; [ $r = 0 ] || [ $r = 23 ] || [ $r = 24 ] || erreur "copie interrompue ($r)"
  chown "$(uid_de "$l"):$(gid_de "$l")" "$PT/$l"; chmod 700 "$PT/$l"
  noter_compte "$l"
}""", """copier_home() {   # $1 = compte local appelant : fusion dans le dossier commun (le plus récent l'emporte, aucun doublon)
  l=$1; h=$(home_de "$l"); [ -d "$h" ] || erreur "dossier personnel introuvable"
  migrer
  recouvert "$h" && { noter_compte "$l"; return 0; }   # c'est déjà le dossier commun : rien à copier
  mkdir -p "$PT/$COMMUN"
  rsync -aHX --update --numeric-ids --exclude=.cache/ --exclude=.local/share/Trash/ --exclude="$REPERE" "$h/" "$PT/$COMMUN/" >/dev/null 2>&1
  r=$?; [ $r = 0 ] || [ $r = 23 ] || [ $r = 24 ] || erreur "copie interrompue ($r)"
  proprietaire "$PT/$COMMUN" "$(uid_de "$l")" "$(gid_de "$l")"; chmod 700 "$PT/$COMMUN"
  noter_compte "$l"
}
appliquer() {   # $1 compte local : le dossier commun est utilisé tout de suite (sans attendre le redémarrage)
  v=$(dossier_pour "$1"); [ -n "$v" ] && recouvrir "$1" "$v"
  return 0
}""")
R("""  comptes=""; [ -f "$MARQ" ] && comptes=""", """  migrer
  comptes=""; [ -f "$MARQ" ] && comptes=""")
R("""  [ -c "/dev/$d" ] || erreur "partition introuvable"
""", """  [ -c "/dev/$d" ] || erreur "partition introuvable"
  # partition déjà POUHOME (clone fait depuis l'autre édition) : fusion, jamais d'effacement
  if [ "$(fstyp -l "/dev/$d" 2>/dev/null)" = "ext2fs POUHOME" ]; then
    kldload -n ext2fs 2>/dev/null; mkdir -p "$PT"
    volume_monte || mount -t ext2fs -o noatime "/dev/$d" "$PT" || erreur "montage impossible"
    copier_home "$QUI"; configurer "$COMMUN" "$QUI"; appliquer "$QUI"; echo "ok"; exit 0
  fi
""")
R("""  copier_home "$QUI"
  configurer "$QUI" "$QUI"
  echo "ok" ;;""", """  copier_home "$QUI"
  configurer "$COMMUN" "$QUI"
  appliquer "$QUI"
  echo "ok" ;;""")
R("""  copier_home "$QUI"; configurer "$QUI" "$QUI"; echo "ok" ;;""",
  """  copier_home "$QUI"; configurer "$COMMUN" "$QUI"; appliquer "$QUI"; echo "ok" ;;""")
R("""  v=${2:-$QUI}; case "$v" in ''|*/*|*..*) erreur "nom invalide" ;; esac
  [ -d "$PT/$v" ] || erreur "dossier $v absent du volume"
  configurer "$v" "$QUI"; echo "ok" ;;""", """  v=${2:-$QUI}; case "$v" in ''|*/*|*..*) erreur "nom invalide" ;; esac
  migrer; [ -d "$PT/$COMMUN" ] || erreur "dossier absent du volume"
  configurer "$COMMUN" "$QUI"; noter_compte "$QUI"; appliquer "$QUI"; echo "ok" ;;""")
R("""demarrer)
  monter_volume || exit 0
""", """demarrer|brancher)
  monter_volume || exit 0
  migrer
""")
R("""    v=$(dossier_pour "$l"); [ -n "$v" ] && recouvrir "$l" "$v" && echo "pouOS : dossier personnel partagé ($v) pour $l"
  done
  exit 0 ;;
stopper)
  mount -p | awk -v p="$PT/" '$3=="nullfs" && index($1,p)==1{print $2}' | while read -r h; do umount "$h" 2>/dev/null || umount -f "$h"; done
  volume_monte && umount "$PT" 2>/dev/null
  exit 0 ;;""", """    h=$(home_de "$l"); deja=0; [ -n "$h" ] && recouvert "$h" && deja=1
    v=$(dossier_pour "$l"); [ -n "$v" ] && recouvrir "$l" "$v" && echo "pouOS : dossier personnel partagé pour $l" && \\
      [ "$1" = brancher ] && [ $deja = 0 ] && signaler "$l" branche
  done
  exit 0 ;;
stopper)
  liberer
  exit 0 ;;
debrancher)
  # disque retiré à chaud : retour immédiat au dossier local (le système continue normalement)
  touches=$(mount -p | awk -v p="$PT/" '$3=="nullfs" && index($1,p)==1{print $2}')
  liberer
  for h in $touches; do l=$(awk -F: -v h="$h" '$6==h{print $1; exit}' /etc/passwd); [ -n "$l" ] && signaler "$l" retire; done
  exit 0 ;;""")
R("""*) echo "usage : pou-home-aide etat|cloner PARTITION|copier|utiliser [COMPTE]|arreter|demarrer|stopper"; exit 2 ;;""",
  """*) echo "usage : pou-home-aide etat|cloner PARTITION|copier|utiliser [COMPTE]|arreter|demarrer|stopper|brancher|debrancher"; exit 2 ;;""")
open(p, "w").write(s)
print("patched")
