exec > /tmp/r3.txt 2>&1
set -x
cp /tmp/pouvpn /usr/local/libexec/pou-vpn; chmod 755 /usr/local/libexec/pou-vpn
/usr/local/libexec/pou-vpn connecter tor
/usr/local/libexec/pou-vpn etat
cat /var/run/pou-vpn/tor.pid; pgrep -lx tor; ps -o user,command -p $(cat /var/run/pou-vpn/tor.pid)
pfctl -a pou/vpn -sn; pfctl -a pou/vpn -sr
tail -8 /var/log/pou-tor.log
sockstat -4l | grep -E ":9040|:5353|:9050"
timeout 15 drill @8.8.8.8 example.com 2>&1 | tail -3
timeout 15 drill example.com 2>&1 | grep -E "SERVER|status|example" | head -4
/usr/local/libexec/pou-vpn coupure on; pfctl -a pou/vpn -sr | head -3
/usr/local/libexec/pou-vpn coupure off
/usr/local/libexec/pou-vpn deconnecter; pgrep -lx tor; ifconfig lo1 2>&1 | head -1; pfctl -a pou/vpn -sr
echo "== riseup intacto"; /usr/local/libexec/pou-vpn liste; /usr/local/libexec/pou-vpn outils
echo FIM
mount -t msdosfs /dev/ada1 /mnt && cp /tmp/r3.txt /mnt/ && umount /mnt
