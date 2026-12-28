while :; do
  /rescue/ps axHww -o pid,tid,stat,wchan,etime,command > /tmp/ps.new 2>&1 && /rescue/mv /tmp/ps.new /tmp/ps.out
  /rescue/sleep 2
done
