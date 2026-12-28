#!/bin/sh
# snap.sh nome : captura a tela do VM em /tmp/snap-nome.png
echo "screendump /tmp/snap-$1.ppm" | socat - UNIX-CONNECT:/tmp/mb.sock >/dev/null 2>&1; sleep 1
convert /tmp/snap-$1.ppm -resize 50% /tmp/snap-$1.png 2>/dev/null; date +%T
