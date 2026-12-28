from PIL import Image, ImageDraw, ImageFont
import numpy as np, sys
FB='/usr/share/fonts/opentype/inter/Inter-Bold.otf'; FL='/usr/share/fonts/opentype/inter/Inter-Medium.otf'
for l in "fr ptbr pt es it de pl ja en".split():
    im=Image.open(f'/tmp/efiw/fond_{l}.png'); mode=im.mode; a=np.asarray(im.convert('RGB')).astype(np.float32)
    y0,y1,x0,x1=158,244,560,1360
    T,B=a[y0-1,x0:x1].copy(),a[y1,x0:x1].copy()
    for y in range(y0,y1):
        t=(y-y0+1)/(y1-y0+1); a[y,x0:x1]=T*(1-t)+B*t
    o=Image.fromarray(a.clip(0,255).astype(np.uint8)); d=ImageDraw.Draw(o)
    fb=ImageFont.truetype(FB,74); fl=ImageFont.truetype(FL,58)
    parts=[("pou",fb,(255,255,255)),("OS",fb,(158,167,255)),(" 1.0",fl,(255,255,255))]
    tw=sum(d.textlength(t,font=f) for t,f,c in parts); x=960-tw/2; y=167-fb.getbbox("pouOS")[1]
    for t,f,c in parts:
        yy=y+(fb.getbbox("O")[3]-fl.getbbox("1")[3]) if f is fl else y
        d.text((x,yy),t,font=f,fill=c); x+=d.textlength(t,font=f)
    o.convert(mode).save(f'/tmp/efiw/new_{l}.png',optimize=True)
Image.open('/tmp/efiw/new_ptbr.png').convert('RGB').resize((960,540)).save('/tmp/efiw/prev.png')
