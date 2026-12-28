#!/bin/sh
# app.sh NOM 'commande' [attente] : lance l'application dans la session de pou (DISPLAY=:0), photographie l'écran, la ferme
n=$1; c=$2; w=${3:-60}
/tmp/vm.sh "pkill -u pou -f 'pouos-assistant' ; su pou -c 'HOME=/home/pou XDG_RUNTIME_DIR=/var/run/xdg/pou DISPLAY=:0 nohup $c >/tmp/app-$n.log 2>&1 &' ; sleep 1; echo lance" 5 3 >/dev/null
sleep $w; /tmp/snap.sh app-$n >/dev/null
/tmp/vm.sh "tail -5 /tmp/app-$n.log; pkill -u pou -f '$c'; echo fini" 6 8
