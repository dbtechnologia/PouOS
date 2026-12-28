#!/bin/sh
# click.sh X Y (pixels 1920x1080) : clic gauche à la position (tablette USB absolue)
X=$(( $1 * 32767 / 1920 )); Y=$(( $2 * 32767 / 1080 ))
( echo "mouse_move $X $Y"; sleep 0.3; echo "mouse_button 1"; sleep 0.15; echo "mouse_button 0"; sleep 0.3 ) | socat - UNIX-CONNECT:/tmp/mb.sock >/dev/null 2>&1
