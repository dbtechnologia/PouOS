import os,json,filecmp,hashlib,sys
S='/home/claude/apps1512/stage'; C='/home/claude/apps1512/caches'; P='/home/claude/apps1512/pkgtree'
poser=[]; retirer={'amd64':[],'i386':[]}
def arv(raiz, eds, modo=None):
    for r,ds,fs in os.walk(raiz):
        for f in sorted(fs):
            lp=os.path.join(r,f); ch='/'+os.path.relpath(lp,raiz)
            if f.startswith('+') and r==raiz: continue
            m = modo(ch,lp) if modo else ('0755' if '/bin/' in ch else '0644')
            for e in eds: poser.append([e,ch,lp,m])
arv(S+'/ia',['amd64','i386']); arv(S+'/pixellab',['amd64','i386']); arv(S+'/directeur',['amd64','i386'])
for e in ('amd64','i386'):
    arv(f'{S}/sinus-{e}',[e])
    for pk in sorted(os.listdir(f'{P}/{e}')):
        arv(f'{P}/{e}/{pk}',[e], lambda ch,lp: '%04o' % (os.lstat(lp).st_mode & 0o7777))
    old,new=f'{C}/{e}-mime',f'{C}/{e}-mime-new'
    for r,ds,fs in os.walk(new):
        for f in fs:
            lp=os.path.join(r,f); rel=os.path.relpath(lp,new); op=os.path.join(old,rel)
            if not os.path.exists(op) or not filecmp.cmp(op,lp,shallow=False): poser.append([e,'/usr/local/share/mime/'+rel,lp,'0644'])
    for r,ds,fs in os.walk(old):
        for f in fs:
            rel=os.path.relpath(os.path.join(r,f),old)
            if not os.path.exists(os.path.join(new,rel)): retirer[e].append('/usr/local/share/mime/'+rel)
    poser.append([e,'/usr/local/share/icons/hicolor/icon-theme.cache',f'{C}/{e}-hic-new/icon-theme.cache','0644'])
    poser.append([e,'/usr/local/share/applications/mimeinfo.cache',f'{C}/{e}-mimeinfo.new','0644'])
    poser.append([e,'/var/db/pkg/local.sqlite',f'/home/claude/apps1512/db/{e}-var.new','0644'])
    poser.append([e,'/conf/base/var/db/pkg/local.sqlite',f'/home/claude/apps1512/db/{e}-conf.new','0644'])
    retirer[e]+= [l.strip() for n in ('pixellab','directeur','sinusoidale') for l in open(f'/home/claude/apps1512/remover-{e}-{n}.txt') if l.strip()]
    retirer[e]=sorted(set(retirer[e]))
uniq={hashlib.sha256(open(lp,'rb').read()).hexdigest(): os.path.getsize(lp) for e,ch,lp,m in poser}
print('poser',len(poser),'retirer',{k:len(v) for k,v in retirer.items()},'único MiB',sum(-(-s//2048)*2048 for s in uniq.values())/2**20)
json.dump({'agrandir_mio':int(sys.argv[1]),'retirer':retirer,'poser':poser},open('/home/claude/apps1512/plano.json','w'))
