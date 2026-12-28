#!/bin/sh
# recrée /tmp/env.sh dans la VM
/tmp/ser.sh "p=\$(pgrep -x plasmashell | head -1); { echo export DISPLAY=:0 XDG_RUNTIME_DIR=/var/run/xdg/pou HOME=/home/pou; echo export XAUTHORITY=\$(ls /tmp/xauth_* | head -1); procstat -e \$p | tr ' ' '\\n' | grep '^DBUS_SESSION_BUS_ADDRESS=' | sed 's/^/export /'; } > /tmp/env.sh; chmod 644 /tmp/env.sh; cat /tmp/env.sh" 6
