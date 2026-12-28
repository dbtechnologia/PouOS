#!/bin/sh
export DISPLAY=:0 XAUTHORITY=$(ls /var/run/sddm/xauth_*) XDG_RUNTIME_DIR=/var/run/xdg/pou
export DBUS_SESSION_BUS_ADDRESS=unix:path=/var/run/xdg/pou/bus
[ -S /var/run/xdg/pou/bus ] || export DBUS_SESSION_BUS_ADDRESS=$(procstat -e $(pgrep -u pou plasmashell) | tr ' ' '\n' | grep ^DBUS | cut -d= -f2-)
plasma-apply-colorscheme BreezeDark 2>&1 | tail -2
