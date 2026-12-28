#!/bin/sh
# put.sh LOCAL DEST : copie un fichier dans la VM par morceaux base64 (ligne série courte)
/tmp/sercmd.sh ": > $2.b64" 2 1 >/dev/null
base64 -w 200 "$1" | while read -r l; do /tmp/sercmd.sh "echo $l >> $2.b64" 1 1 >/dev/null; done
/tmp/sercmd.sh "b64decode -r < $2.b64 > $2; rm $2.b64; wc -c $2" 2 2
