from PIL import Image, ImageDraw, ImageFont
FB='/usr/share/fonts/opentype/inter/Inter-Bold.otf'; FL='/usr/share/fonts/opentype/inter/Inter-Medium.otf'
WHITE=(255,255,255,255); BLUE=(158,167,255,255)
def texte(im, y0, y1, size, cx=None, bg=None, transparent=False, w_sub=0.78):
    d=ImageDraw.Draw(im); W,H=im.size
    if transparent: d.rectangle((0,y0-2,W,y1+2),fill=(0,0,0,0))
    else: d.rectangle((0,y0-2,W,y1+2),fill=bg)
    fb=ImageFont.truetype(FB,size); fl=ImageFont.truetype(FL,int(size*w_sub))
    parts=[("pou",fb,WHITE),("OS",fb,BLUE),(" 1.0",fl,WHITE)]
    tw=sum(d.textlength(t,font=f) for t,f,c in parts)
    # alignement : le haut des capitales de « OS » au même niveau que l'ancien texte
    top=fb.getbbox("pouOS")[1]
    x=(W-tw)/2 if cx is None else cx-tw/2; y=y0-top
    for t,f,c in parts:
        if f is fl: yy=y+(fb.getbbox("O")[3]-fl.getbbox("1")[3])   # même ligne de base
        else: yy=y
        d.text((x,yy),t,font=f,fill=c); x+=d.textlength(t,font=f)
    return im
s=Image.open('/tmp/pouos-splash.png').convert('RGBA'); texte(s,211,254,48,bg=(0,0,0,255)).convert('RGB').save('/home/claude/w16/img/pouos-splash.png')
a=Image.open('/tmp/pouos-arret.png').convert('RGBA'); texte(a,222,253,36,bg=(0,0,0,255)).convert('RGB').save('/home/claude/w16/img/pouos-arret.png')
m=Image.open('/tmp/pouos-marque.png').convert('RGBA')
mm=Image.new('RGBA',m.size,(0,0,0,0)); texte(mm,22,99,76,transparent=True,cx=None)
# la marque est alignée à gauche dans l'original (x=13)
bb=mm.getbbox(); out=Image.new('RGBA',m.size,(0,0,0,0)); out.paste(mm.crop(bb),(13,22+ (77-(bb[3]-bb[1]))//2 ))
out.save('/home/claude/w16/img/pouos-marque.png')
prev=Image.new('RGBA',(640+20+640+20+375,360),(60,60,60,255))
for i,(p,x) in enumerate((('pouos-splash',0),('pouos-arret',660),('pouos-marque',1320))):
    im=Image.open('/home/claude/w16/img/%s.png'%p).convert('RGBA'); prev.paste(im,(x,0),im)
prev.save('/tmp/brand_prev.png')

# Images de repli du chargeur (« FreeBSD ») : remplacées par la marque pouOS, mêmes dimensions
from PIL import ImageOps
marque=Image.open('/home/claude/w16/img/pouos-marque.png').convert('RGBA'); mb=marque.crop(marque.getbbox())
def placer(W,H,src,x=13):
    o=Image.new('RGBA',(W,H),(0,0,0,0)); s=src
    if s.width>W-2*x: s=s.resize((W-2*x,int(s.height*(W-2*x)/s.width)),Image.LANCZOS)
    o.paste(s,(x,(H-s.height)//2),s); return o
placer(385,100,mb).save('/home/claude/w16/img/freebsd-brand.png')
placer(375,100,mb).save('/home/claude/w16/img/freebsd-brand-rev.png')
# installateur : « pouOS 1.0 · Installation » n'est pas traduit ici → seulement la marque
placer(625,100,mb).save('/home/claude/w16/img/freebsd-install-brand-rev.png')
Image.open('/tmp/pouos-logo.png').convert('RGBA').save('/home/claude/w16/img/freebsd-logo-rev.png')
