#!/bin/bash
# sk.sh "texte" : tape le texte puis Entrée via le moniteur QEMU
s="$1"
for ((i=0;i<${#s};i++)); do c="${s:$i:1}"; case "$c" in
 " ") k=spc;; "/") k=slash;; ".") k=dot;; "-") k=minus;; ";") k=semicolon;; "_") k=shift-minus;; "|") k=shift-backslash;; "=") k=equal;; ",") k=comma;; ":") k=shift-semicolon;;
 [A-Z]) k="shift-$(echo $c | tr A-Z a-z)";; *) k="$c";; esac
 echo "sendkey $k" | socat - UNIX-CONNECT:/tmp/mb.sock >/dev/null 2>&1; sleep 0.15; done
echo "sendkey ret" | socat - UNIX-CONNECT:/tmp/mb.sock >/dev/null 2>&1
