#!/bin/sh
export XDG_RUNTIME_DIR=/var/run/xdg/pou
qdbus6 org.kde.Shutdown /Shutdown org.kde.Shutdown.logoutAndReboot
