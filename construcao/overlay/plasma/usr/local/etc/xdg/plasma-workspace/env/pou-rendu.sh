# pouOS — rendu graphique de la session Plasma (lu par startplasma).
# Sans pilote accéléré (scfb/vesa, ou « Vidéo sans échec »), Qt simulerait
# OpenGL sur le processeur : l'écran reste noir avec le curseur pendant de
# longues minutes. On passe au moteur 2D logiciel de Qt, beaucoup plus léger.
if [ -r /var/db/pou/profil ]; then
  . /var/db/pou/profil
  case "$GPU_DRIVER" in
    scfb|vesa)
      export QT_QUICK_BACKEND=software
      export KWIN_COMPOSE=N
      export LIBGL_ALWAYS_SOFTWARE=1
      ;;
  esac
fi
