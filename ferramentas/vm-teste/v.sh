#!/bin/sh
# v.sh 'cmd' [wait]: run in VM serial as logged-in pou
(printf '\r'; sleep 1; printf '%s\r' "$1"; sleep ${2:-4}) | timeout $(( ${2:-4} + 8 )) socat - UNIX-CONNECT:/tmp/ser.sock | tail -n +3 | cut -c1-200
