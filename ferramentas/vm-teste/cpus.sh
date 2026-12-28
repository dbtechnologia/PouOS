#!/bin/sh
# cpus.sh N : temps processeur consommé par commande pendant N s (top 15)
ps -axo pid=,cputime=,ucomm= > /tmp/c1; sleep $1; ps -axo pid=,cputime=,ucomm= > /tmp/c2
awk 'function s(t,  a,n){n=split(t,a,":"); return n==3?a[1]*3600+a[2]*60+a[3]:a[1]*60+a[2]}
 NR==FNR{t[$1]=s($2);next} {d=s($2)-($1 in t?t[$1]:0); c[$3]+=d; tot+=d} END{for(k in c) if(c[k]>0.05) printf "%7.2f %s\n",c[k],k; printf "%7.2f TOTAL\n",tot}' /tmp/c1 /tmp/c2 | sort -nr | head -18
