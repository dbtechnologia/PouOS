#!/bin/sh
# Prépare l'environnement Linux (Debian) livré dans l'ISO, pour que les applications
# Linux, .deb et AppImage fonctionnent HORS LIGNE dès le premier démarrage.
# À lancer sur la machine de construction (Linux, root, accès à deb.debian.org).
#   sh tools/debian-chroot.sh /chemin/debian-chroot
set -eu
C="${1:?dossier de destination}"
mkdir -p "$C"
debootstrap --variant=minbase --arch=amd64 \
  --include=ca-certificates,libgl1,libgtk-3-0,libnss3,libasound2,libpulse0,libxss1,fonts-noto-core,locales,libgl1-mesa-dri,libegl1,libvulkan1,xdg-utils,libxkbcommon0,dbus-x11,dbus-daemon \
  bookworm "$C" http://deb.debian.org/debian/ || true
cp /etc/resolv.conf "$C/etc/resolv.conf"
chroot "$C" /usr/bin/env DEBIAN_FRONTEND=noninteractive /bin/sh -c \
  'apt-get install -y -f --no-install-recommends; dpkg --configure -a; apt-get clean; rm -rf /var/lib/apt/lists/*'
: > "$C/var/lib/pou-prepare"          # marqueur : environnement livré avec l'ISO
rm -f "$C/etc/resolv.conf"
