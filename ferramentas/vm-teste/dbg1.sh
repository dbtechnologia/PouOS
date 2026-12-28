#!/bin/sh
pkill -f "pixellab" 2>/dev/null
export DISPLAY=:0
exec python3.12 -X faulthandler -c "
import faulthandler, sys
faulthandler.dump_traceback_later(75, exit=True)
sys.path.insert(0, '/usr/local/share/pixellab')
from pixellab.app import main
main()
"
