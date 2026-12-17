import sys,os,json,hashlib,re,html
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from check_extract import F
src=json.load(open(F('source_registry','sources.json'),encoding='utf-8'))
ev={'usda_foundation':['fdc_api_guide.html'],'usda_sr_legacy':['fdc_api_guide.html'],'cofid':['govuk_cofid_publication.html','ogl_v3.html']}
def text(p):
    t=open(p,encoding='utf-8',errors='replace').read()
    t=re.sub(r'<[^>]+>',' ',t);return ' '.join(html.unescape(t).split())
for s in src:
    n=bad=0
    for f in s['files']:
        p=F(*f['path'].split('/'));b=open(p,'rb').read();n+=1
        if hashlib.sha256(b).hexdigest()!=f['sha256'] or len(b)!=f['bytes']: bad+=1;print('MISMATCH',f['path'])
    print(s['dataset'],'files',n,'bad',bad)
    listed={f['path'] for f in s['files']}
    for d,_,fs in os.walk(F('raw_sources',s['dataset'])):
        for x in fs:
            r=os.path.relpath(os.path.join(d,x),F()).replace('\\','/')
            if r not in listed: print(' unlisted',r)
    T=' || '.join(text(F('raw_sources',s['dataset'],'licence_evidence',x)) for x in ev[s['dataset']])
    nz=lambda q:re.sub(r'[\s\W]+','',q).lower()
    for e in s['licence_evidence']:
        print(' quote found' if nz(e['quote']) in nz(T) else ' QUOTE NOT FOUND',e['quote'][:80])
    for k in ['except where otherwise stated','third party rights','CC0']:
        i=T.find(k); 
        if i>=0: print('  ctx:',T[max(0,i-150):i+120])
