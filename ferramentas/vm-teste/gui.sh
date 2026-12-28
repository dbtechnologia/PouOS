#!/bin/sh
# gui.sh APP [ARGS] : lança um app na sessão gráfica como o usuário da sessão
U=$(ps -o user= -p $(pgrep -o plasmashell || pgrep -o xfce4-panel) | tr -d ' ')
E=$(procstat -e $(pgrep -o plasmashell || pgrep -o xfce4-panel) 2>/dev/null | tr ' ' '\n' | grep -E '^(DISPLAY|XAUTHORITY|DBUS_SESSION_BUS_ADDRESS|XDG_RUNTIME_DIR|LANG|LC_ALL)=' | tr '\n' ' ')
su -l "$U" -c "env $E $* > /tmp/gui-$U.log 2>&1 &"
echo "lançado como $U"
