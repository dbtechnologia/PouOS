#!/bin/sh
# sync-stage.sh : copie les fichiers de l'overlay modifiés vers stage (liste dans /tmp/changes.txt)
OV=/home/claude/pou-build/overlay; ST=/home/claude/pouiso/stage
: > /tmp/changes.txt
for layer in common plasma; do
  ( cd $OV/$layer && find . -type f ! -name '*.pyc' ! -path '*/__pycache__/*' ) | while read f; do
    f=${f#./}
    src=$OV/$layer/$f
    for dst in "$ST/$f" $( case "$f" in etc/*) echo "$ST/conf/base/$f";; esac ); do
      if [ ! -f "$dst" ] || ! cmp -s "$src" "$dst"; then
        mkdir -p "$(dirname "$dst")"
        cat "$src" > "$dst"
        chmod --reference="$src" "$dst" 2>/dev/null
        echo "${dst#$ST/}" >> /tmp/changes.txt
      fi
    done
  done
done
chmod 600 $ST/usr/local/etc/doas.conf 2>/dev/null
sort -u /tmp/changes.txt -o /tmp/changes.txt; wc -l < /tmp/changes.txt
