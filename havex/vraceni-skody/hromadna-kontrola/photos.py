import warnings;warnings.filterwarnings('ignore')
import pymupdf as fitz,glob,os,json,re
idx=[];os.makedirs('ph',exist_ok=True)
for f in sorted(glob.glob('pdf/*_K.pdf')):
    rz=os.path.basename(f)[:7]; d=fitz.open(f); meta={}; n=0; loc=[]
    for p in d:
        if 'FOTODOKUMENTACE POŠ' not in p.get_text().replace('\xa0',' '): continue
        B=[(b[1],b[4].replace('\xa0',' ')) for b in p.get_text('blocks') if b[6]==0]
        for im in p.get_images(full=True):
            if im[2]<400: continue
            for r in p.get_image_rects(im[0]):
                near=' '.join(t.replace('\n',' | ') for y,t in sorted(B) if r.y1-5<=y<=r.y1+62)
                m=re.match(r'\s*(\d+) \|',near); m2=re.search(r'poškození č\. (\d+)',near)
                num=int(m.group(1)) if m else int(m2.group(1)) if m2 else None
                if m:
                    g=lambda k:(re.search(k+r' \| ([^|]*?) \|',near) or [0,''])[1].strip()
                    meta[num]={'prvek':g('Prvek vozu'),'cast':g('Část vozu'),'druh':g('Druh poškození'),'zp':g('Způsob opravy'),'ak':'NE' if 'Neakcept' in near else 'AK' if 'Akceptovatelné' in near else '?'}
                n+=1; fn=f'ph/{rz}_{n:02d}.jpg'; open(fn,'wb').write(d.extract_image(im[0])['image']); loc.append([rz,num,fn])
    idx+= [e+[meta.get(e[1],{})] for e in loc]
json.dump(idx,open('ph.json','w'),ensure_ascii=False)
print(len(idx),sum(e[1] is None for e in idx))
