#!/bin/bash
# ska.sh "texte" : tape sur un clavier AZERTY (console pouOS) via le moniteur QEMU, puis Entrée
s="$1"
for ((i=0;i<${#s};i++)); do c="${s:$i:1}"; case "$c" in
 " ") k=spc;; "/") k=shift-dot;; ".") k=shift-semicolon;; "-") k=6;; ";") k=comma;; ",") k=m;;
 a) k=q;; q) k=a;; z) k=w;; w) k=z;; m) k=semicolon;; A) k=shift-q;; Q) k=shift-a;; Z) k=shift-w;; W) k=shift-z;; M) k=shift-semicolon;;
 [A-Z]) k="shift-$(echo $c | tr A-Z a-z)";; *) k="$c";; esac
 echo "sendkey $k" | socat - UNIX-CONNECT:/tmp/mb.sock >/dev/null 2>&1; sleep 0.12; done
echo "sendkey ret" | socat - UNIX-CONNECT:/tmp/mb.sock >/dev/null 2>&1
