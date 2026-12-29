import json,glob,base64,hashlib,os,re,sys
src=sys.argv[1]; out=sys.argv[2]
parts={}; meta=None
for f in glob.glob(os.path.join(src,'mcp-remote-devices-Claude_Browser__javascript_tool-*.txt')):
    t=json.load(open(f))[0]['text']
    t=t.lstrip('"')
    if t.startswith('D|'):
        m=re.match(r'D\|(\d+)\|([A-Za-z0-9+/=]*)\|END\|',t)
        if not m: print('trunc/skip',f[-22:],len(t)); continue
        a=int(m.group(1)); d=m.group(2)
        if a in parts and len(parts[a])>=len(d): continue
        parts[a]=d
    elif t.startswith('META|'):
        m=re.match(r'META\|([A-Za-z0-9+/=]*)\|END\|',t); meta=json.loads(base64.b64decode(m.group(1)).decode('utf-8'))
offs=sorted(parts); b64=''
for a in offs:
    if a!=len(b64):
        if a<len(b64): continue
        print('GAP at',len(b64),a); sys.exit(1)
    b64+=parts[a]
print('b64len',len(b64))
big=base64.b64decode(b64)
print('total',len(big),hashlib.sha256(big).hexdigest())
off=0
for m in meta['man']:
    d=os.path.join(out,m['bn']); os.makedirs(d,exist_ok=True)
    open(os.path.join(d,m['name']),'wb').write(big[off:off+m['len']]); off+=m['len']
json.dump(meta,open(os.path.join(out,'_meta.json'),'w'),ensure_ascii=False,indent=1)
print('files',len(meta['man']),'off',off)
