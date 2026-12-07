import json,sys
from PIL import Image, ImageOps, ImageDraw
I=json.load(open(sys.argv[1])); src=sys.argv[2]; out=sys.argv[3]; H=int(sys.argv[4]) if len(sys.argv)>4 else 1100
by={}
for k,v in I.items():
    for d in v['docs']: by.setdefault(d,[]).append(k)
import os; os.makedirs(out,exist_ok=True)
for d,ks in by.items():
    ims=[]
    for k in sorted(ks):
        im=ImageOps.exif_transpose(Image.open(f'{src}/{k}.jpg')).convert('L')
        s=H/im.height; im=im.resize((int(im.width*s),H))
        dr=ImageDraw.Draw(im); dr.rectangle([0,0,140,34],fill=255); dr.text((5,5),k,fill=0)
        ims.append(im)
    W=sum(i.width for i in ims)+10*(len(ims)-1)
    sh=Image.new('L',(W,H),255); x=0
    for i in ims: sh.paste(i,(x,0)); x+=i.width+10
    sh.save(f"{out}/{d.replace('/','_')}.jpg",quality=80)
print(len(by))
