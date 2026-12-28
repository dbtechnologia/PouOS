import sys, importlib.machinery
sys.argv=sys.argv
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
W = importlib.machinery.SourceFileLoader("w", "/home/claude/w16/isowalk.py").load_module()
with open(W.ISO,"rb") as f:
    z=g.Zone(f); v=z.v386 if sys.argv[1]=="i386" else g.Vue(f,0)
    r,_=g.trouver(v,sys.argv[2]); pos,rec,ext,t=r; out=[]; W.walk(v,sys.argv[2],ext,t,out,0)
    for p,e,sz in out: print(sz,p)
