echo "dados-home" > /home/pou/persist-teste.txt
mkdir -p /usr/local/share/pou-teste && echo "dados-app" > /usr/local/share/pou-teste/app.txt
echo '#' > /dev/null
pw useradd persistuser -m -s /bin/sh -c "Usuario Teste" 2>&1 | tail -1
sync
sleep 60
/usr/local/libexec/pou-persistance sync
ls -l /persist/home/pou/persist-teste.txt /persist/upper/ 2>&1 | head -8
grep -c persistuser /persist/etc/master.passwd
cat /var/log/pou-persistance.log | tail -2
