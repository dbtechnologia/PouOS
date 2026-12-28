import sys
p=sys.argv[1]; s=open(p).read()
a='''[ "$METHODE" = manuel ] || [ "$FS" = ufs ] || FS=zfs
'''
assert s.count(a)==1
s=s.replace(a,a+'''# Carte mémoire / clé USB / disque USB : UFS. Au démarrage, le noyau attend (jusqu'à 30 s, pou-amovible.conf) qu'une
# racine UFS apparaisse ; une racine ZFS, elle, est cherchée une seule fois : un lecteur de cartes ou un support USB encore
# « pas prêt » à cet instant (fréquent) faisait échouer le démarrage. Sauf si ZFS a été choisi explicitement.
if [ "$METHODE" != manuel ] && [ "${SYSTEME_FICHIERS:-}" != zfs ]; then
  case "$(/usr/local/libexec/pou-stockage "$DISQUE" 2>/dev/null | awk '{print $1}')" in
    usb|sd) FS=ufs ;;
  esac
fi
''')
open(p,'w').write(s); print("ok",p)
