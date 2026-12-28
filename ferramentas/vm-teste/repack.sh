set -e
ISO=/home/claude/pouiso/pouos-0.1-universal.iso
O=/home/claude/envio/lot0912; mkdir -p $O/raw; cd $O/raw
pk(){ nn=$1; off=$2; cnt=$3; p=pouos-0.1-universal.iso.piece$nn
 if [ "$cnt" = 0 ]; then tail -c +$((off+1)) $ISO > $p; else tail -c +$((off+1)) $ISO | head -c $cnt > $p; fi
 tar -cf - $p | xz -T4 -3 -c > ../pouos-0.1-universal.part$nn.tar.xz; rm $p; ls -l ../pouos-0.1-universal.part$nn.tar.xz; }
pk 00 0 734003200 &
pk 30 $1 $2 &
pk 49 19079905792 0 &
wait
