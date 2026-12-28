#!/bin/sh
# sc.sh 'cmd' [espera] [linhas] : executa no shell root da série e imprime a saída
( printf '\r'; sleep 1; printf '%s\r' "$1"; sleep ${2:-5} ) | timeout $(( ${2:-5} + 20 )) socat - UNIX-CONNECT:/tmp/ser.sock | tr -d '\033' | tail -${3:-25}
