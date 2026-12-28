#!/bin/sh
# ck.sh X Y (pixels 1920x1080) : clic (tablette, déplacements cumulés : retour à 0,0 d'abord)
m(){ echo "$1" | socat - UNIX-CONNECT:/tmp/mb.sock >/dev/null; }
m "mouse_move -40000 -40000"; sleep 0.3
m "mouse_move $(( $1 * 32767 / 1920 )) $(( $2 * 32767 / 1080 ))"; sleep 0.4; m "mouse_button 1"; sleep 0.2; m "mouse_button 0"
