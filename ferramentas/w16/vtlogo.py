from PIL import Image, ImageDraw, ImageFont
W,H=257,219
lg=Image.open('/tmp/pouos-logo.png').convert('RGBA')
a=lg.split()[3]; bb=a.getbbox(); a=a.crop(bb)
s=140/a.height; a=a.resize((int(a.width*s),140),Image.LANCZOS)
im=Image.new('L',(W,H),0); im.paste(255,( (W-a.width)//2, 4), a)
f=ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Bold.otf',42)
d=ImageDraw.Draw(im); t="pouOS 1.0"; tw=d.textlength(t,font=f)
d.text(((W-tw)/2,160),t,font=f,fill=255)
bw=im.point(lambda v:255 if v>=128 else 0).convert('1')
rb=(W+7)//8; out=bytearray(rb*H)
for y in range(H):
    for x in range(W):
        if bw.getpixel((x,y)): out[y*rb+x//8]|=0x80>>(x%8)
assert len(out)==7227
open('/home/claude/w16/vtlogo.bin','wb').write(out)
bw.convert('L').resize((514,438)).save('/tmp/vtlogo_new.png')
