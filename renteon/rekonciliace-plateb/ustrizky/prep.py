import sys
from PIL import Image, ImageOps, ImageFilter
for f in sys.argv[1:]:
    im=Image.open(f).convert('L'); im=ImageOps.autocontrast(im,cutoff=2)
    w,h=im.size; s=2400/max(w,h)
    if s>1: im=im.resize((int(w*s),int(h*s)),Image.LANCZOS)
    im=im.filter(ImageFilter.SHARPEN)
    im.save(f.replace('cz/','prep/').replace('sk/','prep/'))
