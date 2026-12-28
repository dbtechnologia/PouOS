#!/bin/sh
# cl.sh x y : clic en pixels (écran 1280x720)
python3 /home/claude/pouiso/clic.py /tmp/mb.sock $(( $1 * 32767 / 1280 )) $(( $2 * 32767 / 720 ))
