#!/bin/sh
# sh1.sh 'cmd' [att] [lignes] : commande sur shell root ouvert (ttyu0), sortie complète
( printf '\r'; sleep 1; printf '%s\r' "$1"; sleep ${2:-5} ) | timeout $(( ${2:-5} + 25 )) socat - UNIX-CONNECT:/tmp/ser.sock | tr -d '\033' | tail -${3:-40} | cut -c1-200
