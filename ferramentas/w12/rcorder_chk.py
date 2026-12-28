import sys, re, importlib.machinery
g=importlib.machinery.SourceFileLoader("ie","/home/claude/pou-build/tools/isoedit.py").load_module()
ed=sys.argv[1]; f=open('/home/claude/pouiso/pouos-0.1-universal.iso','rb'); z=g.Zone(f); v=z.v386 if ed=="i386" else g.Vue(f,0)
def ls(d):
    r,_=g.trouver(v,d); pos,rec,ext,t=r; data=v.lire(ext,(t+2047)//2048)[:t]; out=[]
    for i,rr in g.entrees(data):
        if rr[32]==1 and rr[33] in (0,1): continue
        try: out.append((g.nom_rec(v,rr),int.from_bytes(rr[2:6],'little'),int.from_bytes(rr[10:14],'little')))
        except Exception: pass
    return out
nodes={}
for d in ("/etc/rc.d","/usr/local/etc/rc.d"):
    for n,e,s in ls(d):
        txt=v.lire(e,(s+2047)//2048)[:s].decode('latin1')
        h={k:[] for k in ("PROVIDE","REQUIRE","BEFORE")}
        for k in h:
            for m in re.finditer(r"^#\s*%s:\s*(.*)$"%k,txt,re.M): h[k]+=m.group(1).split()
        nodes[d+"/"+n]=h
prov={}
for n,h in nodes.items():
    for p in h["PROVIDE"]: prov.setdefault(p,[]).append(n)
edges={n:set() for n in nodes}   # n must run after x  => x -> n
for n,h in nodes.items():
    for r in h["REQUIRE"]:
        for x in prov.get(r,[]): edges[x].add(n)
    for b in h["BEFORE"]:
        for x in prov.get(b,[]): edges[n].add(x)
# cycle detection
sys.setrecursionlimit(10000)
col={}; cyc=[]
def dfs(u,st):
    col[u]=1; st.append(u)
    for w in edges[u]:
        if col.get(w)==1: cyc.append(st[st.index(w):]+[w])
        elif not col.get(w): dfs(w,st)
    st.pop(); col[u]=2
for n in nodes:
    if not col.get(n): dfs(n,[])
print(ed, len(nodes), "scripts; cycles:", len(cyc))
for c in cyc[:10]: print(" -> ".join(x.split('/')[-1] for x in c))
