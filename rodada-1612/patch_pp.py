import sys
for src,dst in (("pp64.orig","pp64.new"),("pp32.orig","pp32.new")):
    s=open(src).read()
    old='''  geom_ouvrir
  fsck_ffs -p "$dp" >/dev/null 2>&1
  mount -o noatime "$dp" /persist 2>>"$LOGF"; r=$?
  geom_fermer
  return $r
}'''
    new='''  geom_ouvrir
  # Après un gel ou un arrêt forcé (bouton), la partition reste « sale » : vérification rapide, puis réparation complète si
  # elle ne suffit pas ; le démarrage du Live n'en dépend jamais (sans partition montée, il continue en mémoire).
  if ! fsck_ffs -p "$dp" >/dev/null 2>&1; then
    journal "fsck -p a échoué sur $dp : réparation complète (fsck -y)"
    fsck_ffs -y "$dp" >>"$LOGF" 2>&1
  fi
  # journal des soft updates (SU+J) : après une coupure brutale, la reprise prend quelques secondes au lieu d'une
  # vérification complète de la partition
  dumpfs -m "$dp" 2>/dev/null | grep -q -- ' -j' || { tunefs -j enable "$dp" >>"$LOGF" 2>&1 && journal "journal SU+J activé sur $dp"; }
  mount -o noatime "$dp" /persist 2>>"$LOGF"; r=$?
  if [ $r != 0 ]; then
    journal "montage refusé : nouvelle réparation de $dp"
    fsck_ffs -y "$dp" >>"$LOGF" 2>&1
    mount -o noatime "$dp" /persist 2>>"$LOGF"; r=$?
  fi
  geom_fermer
  return $r
}'''
    assert s.count(old)==1; s=s.replace(old,new)
    old='''restaurer_etc() {
  [ -d /persist/etc ] || return 0
  if [ -f /persist/etc/master.passwd ]; then
    fusion_passwd /persist/etc/master.passwd /etc/master.passwd > /tmp/mp.$$ && cat /tmp/mp.$$ > /etc/master.passwd
    rm -f /tmp/mp.$$
    pwd_mkdb -p /etc/master.passwd >/dev/null 2>&1
  fi
  if [ -f /persist/etc/group ]; then
    fusion_group /persist/etc/group /etc/group > /tmp/gp.$$ && cat /tmp/gp.$$ > /etc/group
    rm -f /tmp/gp.$$
  fi'''
    new='''# Fichiers de comptes valides (jamais vides ni tronqués) : une coupure pendant une copie ne doit jamais vider les comptes
# du Live (sinon plus de connexion possible au démarrage suivant).
passwd_valide() { [ -s "$1" ] && grep -q '^root:' "$1" && awk -F: '/^#/ || NF == 0 { next } NF != 10 { e = 1 } END { exit e }' "$1"; }
group_valide() { [ -s "$1" ] && grep -q '^wheel:' "$1" && awk -F: '/^#/ || NF == 0 { next } NF != 4 { e = 1 } END { exit e }' "$1"; }
choisir() {   # $1 = test, $2 = fichier persistant : le fichier, ou sa copie précédente s'il est abîmé
  if $1 "$2"; then echo "$2"; elif $1 "$2.precedent"; then journal "$2 abîmé : copie précédente utilisée"; echo "$2.precedent"
  elif [ -e "$2" ]; then journal "$2 abîmé et sans copie valide : ignoré"; fi
}
# copie atomique (fichier temporaire + renommage) : après une coupure, l'ancienne ou la nouvelle version, jamais un morceau
copie_sure() {
  [ -s "$1" ] || return 0
  cmp -s "$1" "$2" 2>/dev/null && return 0
  [ -s "$2" ] && cp -p "$2" "$2.precedent.$$" 2>/dev/null && mv -f "$2.precedent.$$" "$2.precedent"
  cp -p "$1" "$2.nouveau.$$" 2>/dev/null && mv -f "$2.nouveau.$$" "$2"
}

restaurer_etc() {
  [ -d /persist/etc ] || return 0
  p="$(choisir passwd_valide /persist/etc/master.passwd)"
  if [ -n "$p" ]; then
    fusion_passwd "$p" /etc/master.passwd > /tmp/mp.$$ && passwd_valide /tmp/mp.$$ && cat /tmp/mp.$$ > /etc/master.passwd
    rm -f /tmp/mp.$$
    pwd_mkdb -p /etc/master.passwd >/dev/null 2>&1
  fi
  g="$(choisir group_valide /persist/etc/group)"
  if [ -n "$g" ]; then
    fusion_group "$g" /etc/group > /tmp/gp.$$ && group_valide /tmp/gp.$$ && cat /tmp/gp.$$ > /etc/group
    rm -f /tmp/gp.$$
  fi'''
    assert s.count(old)==1; s=s.replace(old,new)
    old='''  cp -p /etc/master.passwd /persist/etc/master.passwd 2>/dev/null
  cp -p /etc/group /persist/etc/group 2>/dev/null'''
    new='''  passwd_valide /etc/master.passwd && copie_sure /etc/master.passwd /persist/etc/master.passwd
  group_valide /etc/group && copie_sure /etc/group /persist/etc/group'''
    assert s.count(old)==1; s=s.replace(old,new)
    open(dst,"w").write(s)
