#!/bin/sh
# push64.sh local remote : copie un fichier (binaire ou texte) via le port série en base64
base64 -w 76 "$1" > /tmp/p64.txt
( printf '\003\r'; sleep 0.5; printf 'rm -f /tmp/x.b64\r'; sleep 0.3
  while IFS= read -r l; do printf 'echo %s >> /tmp/x.b64\r' "$l"; sleep 0.04; done < /tmp/p64.txt
  printf 'openssl base64 -d -in /tmp/x.b64 -out %s; chmod 755 %s; wc -c %s\r' "$2" "$2" "$2"; sleep 2 ) | timeout 400 socat - UNIX-CONNECT:/tmp/ser.sock | tail -2
