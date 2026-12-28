#!/bin/sh
export DISPLAY=:0 XAUTHORITY=/tmp/xa XDG_RUNTIME_DIR=/var/run/xdg/pou
qdbus6 org.kde.Shutdown /Shutdown org.kde.Shutdown.logoutAndShutdown
