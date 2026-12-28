#!/bin/sh
# vm.sh 'cmd' [attente] [lignes] : exécute sur le shell série root (se connecte si besoin)
( printf '\r'; sleep 1; printf 'root\r'; sleep 3; printf '\r'; sleep 1; printf '%s\r' "$1"; sleep ${2:-8} ) | timeout $(( ${2:-8} + 30 )) socat - UNIX-CONNECT:/tmp/ser.sock | tr -d '\033' | tail -${3:-30} | cut -c1-180
