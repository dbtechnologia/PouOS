#!/bin/sh
export DISPLAY=:0 XAUTHORITY=/tmp/xa XDG_RUNTIME_DIR=/var/run/xdg/pou
echo "services:"; qdbus6 | grep -iE "PowerManagement|Solid|powerdevil"
echo "CanSuspend:"; qdbus6 org.freedesktop.PowerManagement /org/freedesktop/PowerManagement org.freedesktop.PowerManagement.CanSuspend 2>&1
echo "CanShutdown/ksmserver:"; qdbus6 org.kde.LogoutPrompt /LogoutPrompt 2>&1 | head -3
