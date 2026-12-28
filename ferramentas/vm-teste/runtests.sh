#!/bin/sh
export QT_QPA_PLATFORM=offscreen HOME=/tmp
echo "== directeur"; cd /tmp/ptests/directeur && PYTHONPATH=/usr/local/share/directeur python3.12 test_core.py 2>&1 | tail -8; echo "RC=$?"
echo "== pixellab core"; cd /tmp/ptests/pixellab && PYTHONPATH=/usr/local/share/pixellab python3.12 test_core.py 2>&1 | tail -8
echo "== pixellab gui"; PYTHONPATH=/usr/local/share/pixellab python3.12 test_gui.py 2>&1 | tail -8
echo "== sinusoidale selftest"; /tmp/ptests/sinus/sinusoidale-selftest 2>&1 | tail -12
echo "== FIM"
