#!/bin/sh
U=$(ps -o user= -p $(pgrep -o plasmashell || pgrep -o xfce4-panel) | tr -d ' ')
E=$(procstat -e $(pgrep -o plasmashell || pgrep -o xfce4-panel) 2>/dev/null | tr ' ' '\n' | grep -E '^(DISPLAY|XAUTHORITY|DBUS_SESSION_BUS_ADDRESS|XDG_RUNTIME_DIR|LANG|LC_ALL|HOME|PATH)=' | tr '\n' ' ')
rm -f /tmp/kt.out
su -l "$U" -c "env $E ktrace -i -t cnisw -f /tmp/kt.out $* > /tmp/gui-$U.log 2>&1 &"
echo "lance $U $(date +%s)"
