P=$(pgrep -x xfce4-session | head -1)
ENVS=$(procstat -e $P | tr ' ' '\n' | grep -E '^(DBUS_SESSION_BUS_ADDRESS|XDG_RUNTIME_DIR|XAUTHORITY|DISPLAY|HOME|XDG_CONFIG_DIRS|XDG_DATA_DIRS)=' | sed 's/^/export /' | tr '\n' ';')
echo "$ENVS" | cut -c1-300
su -m pou -c "$ENVS xfce4-panel -r; sleep 8; ls -la /home/pou/.config/xfce4/panel/" 2>&1 | grep -v dconf | head
