#!/bin/sh
# push.sh fichier_local fichier_vm : copie un fichier TEXTE vers la VM via le port série
( printf '\003\r'; sleep 0.5; printf "cat > %s <<'POUEOF'\r" "$2"; sleep 0.3; while IFS= read -r l; do printf '%s\r' "$l"; sleep 0.03; done < "$1"; printf 'POUEOF\rwc -c %s\r' "$2"; sleep 1.5 ) | timeout 180 socat - UNIX-CONNECT:/tmp/ser.sock | tail -2
