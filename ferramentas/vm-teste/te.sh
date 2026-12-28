#!/bin/sh
P=$(pgrep -u pou xfce4-session | head -1)
procstat -e $P | tr ' ' '\n' | grep -E '^(DBUS_SESSION_BUS_ADDRESS|XDG_RUNTIME_DIR|DISPLAY|XAUTHORITY|LANG|HOME)=' > /tmp/pou.env
echo PATH=/usr/local/bin:/usr/bin:/bin >> /tmp/pou.env
sed 's#/tmp/f/pou-enregistreur#/usr/local/bin/pou-enregistreur#' /tmp/f/test_enr.py > /tmp/test_enr.py
daemon -u pou -o /tmp/enr.log env $(cat /tmp/pou.env | tr '\n' ' ') /usr/local/bin/python3.12 /tmp/test_enr.py 10
