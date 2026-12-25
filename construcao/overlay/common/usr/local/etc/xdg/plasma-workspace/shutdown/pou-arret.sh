#!/bin/sh
# pouOS — à la fermeture de la session : écran d'animation pouOS (voir pou-arret-ecran)
nohup /usr/local/bin/pou-arret-ecran >/dev/null 2>&1 &
exit 0
