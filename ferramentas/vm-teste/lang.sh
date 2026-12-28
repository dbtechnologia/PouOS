#!/bin/sh
export DISPLAY=:0 XAUTHORITY=/tmp/xa XDG_RUNTIME_DIR=/var/run/xdg/pou
doas -n /usr/local/libexec/pou-langue-appliquer ptbr
qdbus6 org.kde.Shutdown /Shutdown org.kde.Shutdown.logout
