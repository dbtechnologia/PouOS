#!/bin/sh
echo "screendump /tmp/b1.ppm" | socat - UNIX-CONNECT:/tmp/mb.sock >/dev/null; sleep 0.5; python3 -c "
from PIL import Image; im=Image.open('/tmp/b1.ppm'); im.thumbnail((960,540)); im.save('/tmp/b1.png')"
