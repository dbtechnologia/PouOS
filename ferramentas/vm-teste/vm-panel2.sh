gtk-update-icon-cache -q -f -t /usr/local/share/icons/hicolor; echo cache-rc=$?
P=$(pgrep -x xfce4-session | head -1)
ENVS=$(procstat -e $P | tr ' ' '\n' | grep -E '^(DBUS_SESSION_BUS_ADDRESS|XDG_RUNTIME_DIR|XAUTHORITY|DISPLAY|HOME)=' | sed 's/^/export /' | tr '\n' ';')
su -m pou -c "$ENVS xfce4-panel -r" 2>&1 | grep -v dconf | head -3
