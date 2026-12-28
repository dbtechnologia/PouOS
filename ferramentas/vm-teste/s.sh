#!/bin/sh
(printf '%s\r' "$1"; sleep ${2:-4}) | timeout $(( ${2:-4} + 8 )) socat - UNIX-CONNECT:/tmp/ser.sock | tail -n +2 | cut -c1-200
