#!/bin/sh
set -e
B=/home/claude/pou-build/_build-i386; OLD=$B/pouos-legere-0.1-i386.iso; NEW=$B/test-serie.iso; S=/home/claude/stage386
rm -f "$NEW"
xorriso -indev "$OLD" -outdev "$NEW" ${RMS:+-rm $RMS --} -map "$S" / \
  -boot_image any discard \
  -boot_image any bin_path=/boot/cdboot -boot_image any emul_type=no_emulation -boot_image any boot_info_table=off \
  -publisher "Projet pouOS" -volid "pouOS 1.0 installer" -commit -end > /tmp/remaster386t.log 2>&1
POU_SANS_EFI=1 python3 /home/claude/pou-build/tools/hybrid.py "$NEW" $B/root/boot/pmbr $B/root/boot/isoboot
ls -la "$NEW"
