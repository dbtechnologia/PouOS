# Compara o manifesto da ISO de 16/12 com o da montagem do GitHub (por edição)
import sys, collections
def ler(p):
    d = {}
    for l in open(p, encoding="utf-8", errors="replace"):
        c = l.rstrip("\n").split("\t")
        if len(c) >= 3: d[c[0]] = (int(c[1] or 0), c[2])
    return d
for ed in ("amd64", "i386"):
    iso = ler(f"/home/claude/w27/manif-iso-{ed}.tsv"); gh = ler(f"/tmp/art/manifesto-{ed}.tsv")
    so_iso = [p for p in iso if p not in gh]; so_gh = [p for p in gh if p not in iso]
    dif = [p for p in iso if p in gh and iso[p][1] != gh[p][1]]
    tam = lambda L, D: sum(D[p][0] for p in L)
    print(f"== {ed}: ISO {len(iso)} arquivos ({tam(iso,iso)/2**30:.1f} GiB), GitHub {len(gh)} ({tam(gh,gh)/2**30:.1f} GiB)")
    print(f"   iguais: {len(iso)-len(so_iso)-len(dif)}  diferentes: {len(dif)} ({tam(dif,iso)/2**30:.2f} GiB)  só na ISO: {len(so_iso)} ({tam(so_iso,iso)/2**30:.2f} GiB)  só no GitHub: {len(so_gh)}")
    por = collections.Counter()
    for p in dif + so_iso:
        por["/".join(p.split("/")[:4])] += iso[p][0]
    for k, v in por.most_common(15): print(f"     {v/2**20:9.1f} MiB  {k}")
    with open(f"/home/claude/w27/delta-{ed}.txt", "w") as o:
        for p in sorted(dif + so_iso): o.write(f"{p}\t{iso[p][0]}\t{iso[p][1]}\n")
