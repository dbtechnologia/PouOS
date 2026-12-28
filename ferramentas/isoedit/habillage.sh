#!/bin/sh
# Habillage pouOS : écran de connexion sans logo KDE, animation de session.
# usage : habillage.sh RACINE
ROOT="$1"
T="$ROOT/usr/local/share/sddm/themes"
python3 "$(dirname "$0")/loader-silence.py" "$ROOT/boot" || true
[ -d "$T/breeze" ] || exit 0
rm -rf "$T/pouos"; cp -R "$T/breeze" "$T/pouos"
cp "$ROOT/usr/local/share/pou/pou-logo-couleur.png" "$T/pouos/pou-logo.png" 2>/dev/null
cp "$ROOT/usr/local/share/pou/fonds-dynamiques/Montagnes/nuit.jpg" "$T/pouos/fond.jpg" 2>/dev/null
cat > "$T/pouos/theme.conf" <<EOT
[General]
showlogo=shown
showClock=true
logo=/usr/local/share/sddm/themes/pouos/pou-logo.png
type=image
color=#12141C
fontSize=10
background=/usr/local/share/sddm/themes/pouos/fond.jpg
needsFullUserModel=false
EOT
sed -i 's/^Name=.*/Name=pouOS/; /^Name\[/d; s/^Description=.*/Description=pouOS/; /^Description\[/d' "$T/pouos/metadata.desktop"
rm -f "$T/pouos/preview.png" "$T/pouos/default-logo.svg"
sed -i 's/^Current=.*/Current=pouos/' "$ROOT/usr/local/etc/sddm.conf" 2>/dev/null
# « Réglages Système » de pouOS remplace l'entrée KDE (qui reste accessible via « Tous les réglages KDE… »)
for f in systemsettings kdesystemsettings; do
  d="$ROOT/usr/local/share/applications/$f.desktop"
  [ -f "$d" ] && ! grep -q '^NoDisplay=true' "$d" && sed -i '/^\[Desktop Entry\]/a NoDisplay=true' "$d"
done
exit 0
