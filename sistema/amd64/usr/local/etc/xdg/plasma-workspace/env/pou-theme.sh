# pouOS — les applications GTK (Firefox…) suivent le thème clair/sombre de KDE en direct
case ":${GTK_MODULES}:" in
  *colorreload-gtk-module*) ;;
  *) export GTK_MODULES="${GTK_MODULES:+$GTK_MODULES:}colorreload-gtk-module" ;;
esac
