#!/bin/sh
# xk.sh X Y [X Y...] : clic XTEST dans la VM ; puis capture après $W s
/tmp/sercmd.sh "python3.12 /tmp/xc.py $*" 3 1 >/dev/null; sleep ${W:-15}; /tmp/sh.sh
