#!/bin/sh
# livein.sh : (BIOS) ouvre un shell root sur la série depuis le Live, via le clavier virtuel
sleep ${1:-200}
echo 'sendkey ctrl-alt-f2' | socat - UNIX-CONNECT:/tmp/mb.sock >/dev/null; sleep 4
/tmp/sk.py 'root' --enter; sleep 5
/tmp/sk.py 'kbdcontrol 6l us' --enter; sleep 2
/tmp/sk.py "echo 'ttyu0 \"/usr/libexec/getty 3wire\" vt100 on secure' >> /etc/ttys; kill -HUP 1" --enter; sleep 8
( printf '\003\r'; sleep 2; printf 'root\r'; sleep 3; printf '\r'; sleep 2; printf 'sysctl -n machdep.bootmethod; geom disk list | grep Name:\r'; sleep 3 ) | timeout 30 socat - UNIX-CONNECT:/tmp/ser.sock | tr -d '\033' | tail -4
