#!/bin/sh
export DISPLAY=:0 XAUTHORITY=/tmp/xa XDG_RUNTIME_DIR=/var/run/xdg/pou
export DBUS_SESSION_BUS_ADDRESS=$(procstat -e $(pgrep -u pou plasmashell) | tr ' ' '\n' | grep '^DBUS_SESSION' | cut -d= -f2-)
echo "bus=$DBUS_SESSION_BUS_ADDRESS"
qdbus6 | grep -iE "Shutdown|ksmserver|LogoutPrompt|SessionManager|ScreenSaver"
echo "--"; qdbus6 org.kde.Shutdown /Shutdown 2>&1 | head -20
