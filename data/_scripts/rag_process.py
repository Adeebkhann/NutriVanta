"""Extract, chunk and register the RAG documents. Run: python -I rag_process.py
Text is never rewritten: only whitespace/line breaks are collapsed."""
import os,re,json,glob,hashlib,html,subprocess
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
RAG=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','rag'))
TODAY='2026-12-14'
def ws(s): return re.sub(r'\s+',' ',s).strip()
def wc(s): return len(s.split())

# ---------- extraction: each returns (full_text, [(page, heading, ref, paragraph)]) ----------
def pdftext(path):
    return subprocess.run(['pdftotext','-enc','UTF-8',path,'-'],capture_output=True,check=True).stdout.decode('utf-8')
FOOT=re.compile(r'^(Page \d+ \||Dietary Guidelines for Americans, 20\d\d.20\d\d \||.*\| Page \d+$|\d{1,3}$|January 2026$)')
def pdf_units(path,pages,heading_for,headings=()):
    full=pdftext(path); units=[]; cur=None
    for n,pg in enumerate(full.split('\f'),1):
        if n not in pages: continue
        cur=heading_for(n); k=0
        for block in re.split(r'\n\s*\n',pg):
            lines=[l for l in block.split('\n') if l.strip() and not FOOT.match(l.strip())]
            if not lines: continue
            t=ws(' '.join(lines))
            if t in headings: cur=t; continue
            for h in headings:
                if t.startswith(h+' '): cur=h; t=t[len(h):].strip()
            if wc(t)<4 and not t.endswith(('.',':')): continue  # graphic labels / running heads
            k+=1; units.append((n,cur,'page %d block %d'%(n,k),t))
    return full,units

SKIP={'table-wrap','fig','table-wrap-group','fig-group','ref-list','disp-formula','supplementary-material'}
def xtext(e):
    out=[e.text or '']
    for c in e:
        if c.tag not in SKIP: out.append(xtext(c))
        out.append(c.tail or '')
    return ''.join(out)
def jats(path):
    root=ET.fromstring(open(path,'rb').read())
    units=[]; full=[]
    def walk(el,titles,ref,counter):
        for c in el:
            if c.tag=='sec':
                t=c.find('title'); tt=ws(xtext(t)) if t is not None else ''
                counter['s']+=1
                walk(c,titles+[tt] if tt else titles,c.get('id') or 'sec%d'%counter['s'],counter)
            elif c.tag in ('p','list','def-list'):
                s=ws(' '.join(xtext(i) for i in c.findall('list-item'))) if c.tag=='list' else ws(xtext(c))
                if s:
                    counter[ref]=counter.get(ref,0)+1
                    units.append((None,' > '.join(titles) or None,'%s paragraph %d'%(ref,counter[ref]),s))
            elif c.tag in ('boxed-text','disp-quote'): walk(c,titles,ref,counter)
    ct={'s':0}
    for a in root.findall('.//article-meta/abstract'):
        walk(a,['Abstract'],'abstract',ct)
    body=root.find('.//body'); walk(body,[],'body',ct)
    for part in [root.find('.//article-meta/title-group')]+root.findall('.//article-meta/abstract')+[body,root.find('.//back')]:
        if part is not None:
            for e in part.iter():
                if e.tag in ('p','title','article-title','mixed-citation','element-citation'):
                    full.append(ws(''.join(e.itertext())))
    return '\n\n'.join(x for x in full if x),units,root

class Art(HTMLParser):
    def __init__(s):
        super().__init__(); s.on=False; s.buf=[]; s.tag=None; s.items=[]; s.skip=0
    def handle_starttag(s,t,a):
        a=dict(a)
        if t=='article' and a.get('id')=='main-content': s.on=True
        if t in('script','style'): s.skip+=1
        if s.on and t in ('h1','h2','h3','h4','p','li','tr'): s.flush(); s.tag=t
        if t=='br': s.buf.append(' ')
    def handle_endtag(s,t):
        if t in('script','style'): s.skip-=1
        if s.on and t in ('h1','h2','h3','h4','p','li','tr','ul','ol','div','table'): s.flush()
        if t=='article': s.flush(); s.on=False
    def handle_data(s,d):
        if s.on and not s.skip: s.buf.append(d)
    def flush(s):
        t=ws(''.join(s.buf)); s.buf=[]
        if t: s.items.append((s.tag,t))
def fda(path):
    p=Art(); p.feed(open(path,encoding='utf-8').read()); units=[]; head=None; k=0
    for tag,t in p.items:
        if t.startswith('Content current as of'): break
        if tag in('h1','h2','h3','h4'): head=t; continue
        if tag=='li' and head=='How to Understand and Use the Nutrition Facts Label': continue  # related-resource/navigation links
        k+=1; units.append((None,head,'block %d'%k,t))
    return '\n\n'.join(t for _,t in p.items),units

def medline(path):
    r=ET.fromstring(open(path,'rb').read())
    d=r.find('.//document'); f={c.get('name'):c for c in d.findall('content') if c.get('name')=='FullSummary'}['FullSummary']
    s=html.unescape(''.join(f.itertext()))
    s=re.sub(r'</?span[^>]*>','',s); s=re.sub(r'</(p|li|ul)>','\n\n',s); s=html.unescape(re.sub(r'<[^>]+>','',s))
    paras=[ws(x) for x in s.split('\n\n') if ws(x)]
    return '\n\n'.join(paras),[(None,'Vegetarian Diet','summary paragraph %d'%i,t) for i,t in enumerate(paras,1)]

# ---------- chunking: 150-400 words, never across page or section ----------
def split_long(t):
    if wc(t)<=400: return [t]
    out=[];cur=''
    for s in re.split(r'(?<=[.!?\]]) (?=[A-Z(])',t):
        if cur and wc(cur)+wc(s)>300: out.append(cur); cur=s
        else: cur=(cur+' '+s).strip()
    if cur: out.append(cur)
    return out
def chunk(units,merge_sections=False):
    ch=[]
    for page,head,ref,t in units:
        parts=split_long(t)
        for i,part in enumerate(parts,1):
            r=ref+(' part %d'%i if len(parts)>1 else '')
            last=ch[-1] if ch else None
            if last and last['page']==page and (merge_sections or last['head']==head) and (wc(last['text'])<150 or wc(part)<60) and wc(last['text'])+wc(part)<=420:
                last['text']+='\n\n'+part; last['refs'].append(r)
                if last['head']!=head and head and head not in (last['head'] or ''):
                    last['head']=(last['head']+' | ' if last['head'] else '')+head
            else: ch.append(dict(page=page,head=head,refs=[r],text=part))
    return ch

FLAGS={'weight_loss_or_obesity':r'weight[- ]loss|los(e|ing) weight|weight (management|reduction|control)|obes|overweight|calorie deficit|body mass index|\bBMI\b',
 'disease_or_treatment':r'diabet|cardiovascular|coronary|heart disease|stroke|cancer|hypertensi|blood pressure|metabolic syndrome|\btreat(ment|ed|ing|s)?\b|therap|patients?\b|chronic disease|an[ae]mi[ac]|deficiency|disorder',
 'supplement_dosing':r'supplement[^.]{0,80}\d+\s?(mg|µg|μg|mcg|IU)\b|\d+\s?(mg|µg|μg|mcg|IU)\b[^.]{0,80}supplement',
 'non_adult_or_pregnancy':r'\binfants?\b|toddler|children|adolescen|pregnan|lactati|breastf'}
def flags(t,h):
    s=(h or '')+' '+t
    f=[k for k,v in FLAGS.items() if re.search(v,s,re.I)]
    return f or None

# ---------- source definitions ----------
DG='U.S. Department of Agriculture and U.S. Department of Health and Human Services'
DGQ='The information presented on DietaryGuidelines.gov website is considered public domain information. This means it may be freely distributed and copied — but please include a link to our website and acknowledge USDA and HHS as the source.'
DGU='https://www.dietaryguidelines.gov/policy-and-links'
PD=dict(licence_name='U.S. federal government work (public domain in the United States)',commercial_use_allowed=True,
 reuse_permissions='Reproduce and redistribute text; third-party images, logos, trademarks and licensed material are excluded and were not extracted.')
S={}
S['us-dga-2025-2030']=dict(PD,title='Dietary Guidelines for Americans, 2025-2030',author=DG,publisher=DG,publication_date='2026-01',edition_or_version='2025-2030',
 licence_url=DGU,licence_statement_quoted=DGQ,attribution_requirements='Acknowledge USDA and HHS; link to DietaryGuidelines.gov.',
 source_url='https://www.dietaryguidelines.gov/',document_type='government dietary guideline',jurisdiction='United States',applicable_population='US population (all life stages); not India-specific',
 topic_tags=['healthy eating','food groups','whole grains','plant protein','vegetarian','practical habits'],currency_status='current US edition',
 verification_status='verified_with_caveat: the quoted statement is on DietaryGuidelines.gov; the PDF is served from realfood.gov, carries no licence line, and no realfood.gov policy page was found')
S['us-dga-2020-2025']=dict(PD,title='Dietary Guidelines for Americans, 2020-2025',author=DG,publisher=DG,publication_date='2020-12',edition_or_version='9th edition',
 licence_url=DGU,licence_statement_quoted=DGQ,attribution_requirements='Suggested citation: U.S. Department of Agriculture and U.S. Department of Health and Human Services. Dietary Guidelines for Americans, 2020-2025. 9th Edition. December 2020.',
 source_url='https://www.dietaryguidelines.gov/',document_type='government dietary guideline',jurisdiction='United States',applicable_population='US adults (chunked: chapters 1, 4 and 6 only)',
 topic_tags=['healthy eating','food groups','dietary diversity','whole grains','fibre','fruit and vegetables','vegetarian pattern'],
 currency_status='SUPERSEDED by the 2025-2030 edition',verification_status='verified')
S['uk-eatwell-booklet']=dict(title='The Eatwell Guide: helping you eat a healthy, balanced diet (booklet)',author='Public Health England with the Welsh Government, Food Standards Scotland and the Food Standards Agency in Northern Ireland',publisher='Public Health England',
 publication_date='2018-09',edition_or_version='September 2018 v4 (Gateway 2015588)',licence_name='Open Government Licence v3.0',licence_url='https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/',
 licence_statement_quoted='© Crown copyright 2018 ... You may re-use this information (excluding logos) free of charge in any format or medium, under the terms of the Open Government Licence v3.0. ... Where we have identified any third party copyright information you will need to obtain permission from the copyright holders concerned.',
 reuse_permissions='Copy, adapt and redistribute, including commercially, excluding logos and identified third-party material.',commercial_use_allowed=True,
 attribution_requirements='Acknowledge Crown copyright / Public Health England and link to OGL v3.0; do not imply official endorsement.',
 source_url='https://www.gov.uk/government/publications/the-eatwell-guide',document_type='government public education booklet',jurisdiction='United Kingdom',applicable_population='UK general population aged over 2 (adults and children)',
 topic_tags=['healthy eating','food groups','whole grains','pulses','fruit and vegetables','food labels','practical habits'],currency_status='current on GOV.UK at retrieval; dated 2018',verification_status='verified')
S['us-fda-nutrition-label']=dict(PD,title='How to Understand and Use the Nutrition Facts Label',author='U.S. Food and Drug Administration',publisher='U.S. Food and Drug Administration',publication_date='2024-03-05',edition_or_version='content current as of 03/05/2024',
 licence_url='https://www.fda.gov/about-fda/about-website/website-policies',
 licence_statement_quoted='Unless otherwise noted, the contents of the FDA website (www.fda.gov) — both text and graphics — are not copyrighted. They are in the public domain and may be republished, reprinted and otherwise used freely by anyone without the need to obtain permission from FDA. Credit to the U.S. Food and Drug Administration as the source is appreciated but not required.',
 attribution_requirements='Credit to FDA appreciated, not required.',source_url='https://www.fda.gov/food/nutrition-facts-label/how-understand-and-use-nutrition-facts-label',document_type='government consumer education web page',jurisdiction='United States',
 applicable_population='US consumers; label format differs from Indian (FSSAI) labels',topic_tags=['food labels','practical habits','fibre','vitamins and minerals'],currency_status='as of 2024-03-05',verification_status='verified')
S['us-medlineplus-vegetarian']=dict(PD,title='Vegetarian Diet (MedlinePlus health topic summary)',author='National Library of Medicine (summary credited to United States Department of Agriculture)',publisher='National Library of Medicine',publication_date=None,edition_or_version=None,
 licence_url='https://medlineplus.gov/about/using/usingcontent/',
 licence_statement_quoted='Works produced by the federal government are not copyrighted under U.S. law. You may reproduce, redistribute, and link freely to non-copyrighted content, including on social media. MedlinePlus information that is in the public domain includes ... Summaries on health topic pages',
 attribution_requirements='Include "Courtesy of MedlinePlus from the National Library of Medicine" or "Source: MedlinePlus, National Library of Medicine."',source_url='https://medlineplus.gov/vegetariandiet.html',
 document_type='government consumer health summary (web service XML)',jurisdiction='United States',applicable_population='general public',topic_tags=['vegetarian','vitamin B12','iron','plant protein'],currency_status='as served at retrieval',verification_status='verified')

PMC={'10989233':['cereals','whole vs refined grains','fibre'],'10989235':['pulses','legumes','plant protein'],'10845895':['fruit and vegetables'],
 '10619389':['fibre'],'10870973':['iron','vitamins and minerals'],'5188422':['vitamin B12','vegetarian'],'10417564':['plant protein','pulses','protein quality'],
 '8537570':['India','anaemia','vegetarian','iron'],'10755415':['India','dietary diversity','ultra-processed food'],'13053941':['India','food labels']}
MONTH={}
def jats_meta(root,pid,tags):
    am=root.find('.//article-meta')
    names=[]
    for c in am.findall('.//contrib[@contrib-type="author"]'):
        sn=c.findtext('.//surname'); gn=c.findtext('.//given-names')
        if sn: names.append(ws('%s %s'%(gn or '',sn)))
    dates={}
    for d in am.findall('pub-date'):
        k=d.get('pub-type') or d.get('date-type')
        y,m,dd=d.findtext('year'),d.findtext('month'),d.findtext('day')
        dates[k]='-'.join([y]+([m.zfill(2)] if m else [])+([dd.zfill(2)] if m and dd else []))
    date=dates.get('epub') or dates.get('pub') or next(iter(dates.values()),None)
    lic=am.find('.//permissions/license'); lp=ws(''.join(lic.find('license-p').itertext()))
    ref=next((e.text for e in lic.iter() if e.tag.endswith('license_ref')),None)
    assert ref and ref.rstrip('/').endswith('/by/4.0'),(pid,ref)
    j=root.findtext('.//journal-title'); vol=am.findtext('volume'); doi=am.findtext('article-id[@pub-id-type="doi"]')
    title=ws(''.join(am.find('.//article-title').itertext()))
    india=pid in ('8537570','10755415','13053941'); nnr=pid.startswith(('1098923','10845895','10619389','10870973'))
    return dict(title=title,author=', '.join(names),publisher=root.findtext('.//publisher-name'),publication_date=date,edition_or_version='PMC%s.1; %s %s; doi:%s'%(pid,j,vol or '',doi),
     licence_name='CC BY 4.0',licence_url=ref,licence_statement_quoted=lp,reuse_permissions='Share and adapt for any purpose, including commercial, with attribution and indication of changes. Third-party material with its own credit line is excluded; tables and figures were not chunked.',
     commercial_use_allowed=True,attribution_requirements='%s. %s. %s. doi:%s. CC BY 4.0; indicate changes (text extracted and chunked).'%(', '.join(names),title,j,doi),
     source_url='https://pmc.ncbi.nlm.nih.gov/articles/PMC%s/'%pid,document_type='peer-reviewed journal article (JATS XML)',
     jurisdiction='India' if india else ('Nordic and Baltic countries' if nnr else None),
     applicable_population={'8537570':'India, mainly rural, predominantly vegetarian diets (narrative review; includes women and children)','10755415':'Indian adults','13053941':'urban consumers in Kochi, India','5188422':'vegetarians and vegans (all life stages)'}.get(pid,'Nordic/Baltic general population' if nnr else None),
     topic_tags=tags,currency_status='older review (2016)' if pid=='5188422' else None,verification_status='verified: CC BY in article licence element and PMC cloud metadata; XML md5 matches metadata')

DL={}
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'rag_download.py'),encoding='utf-8').read().split('for sid,(fn,url)')[0],DL:={'__file__':__file__})
DOCS=DL['DOCS']
order=list(S)+['pmc'+p for p in PMC]
records=[]
for sid in order:
    fn,url=DOCS[sid]; path=os.path.join(RAG,'original_documents',sid,fn); raw=open(path,'rb').read(); pages=None; merge=False
    if fn.endswith('.pdf'):
        pages=pdftext(path).count('\f')
        if sid=='us-dga-2020-2025':
            sel=set(range(31,64))|set(range(105,120))|set(range(135,144))
            hf=lambda n:'Chapter 1: Nutrition and Health Across the Lifespan' if n<=63 else ('Chapter 4: Adults' if n<=119 else 'Chapter 6: Older Adults')
            full,u=pdf_units(path,sel,hf); method='pdftotext (default reading order), chapter heading from printed page footers; line breaks collapsed'; merge=True
        elif sid=='us-dga-2025-2030':
            H=('Message from the Secretaries','Eat the Right Amount for You','Prioritize Protein Foods at Every Meal','Consume Dairy','Gut Health','Eat Vegetables & Fruits Throughout the Day','Incorporate Healthy Fats','Focus on Whole Grains','Limit Highly Processed Foods, Added Sugars, & Refined Carbohydrates','Added Sugars','Limit Alcoholic Beverages','Sodium','Special Populations & Considerations','Infancy & Early Childhood (Birth-4 Years)','Introducing Food to Infants & Toddlers','Middle Childhood (5-10 Years)','Adolescence (11-18 Years)','Young Adulthood','Pregnant Women','Lactating Women','Older Adults','Individuals with Chronic Disease','Vegetarians & Vegans')
            full,u=pdf_units(path,set(range(2,pages+1)),lambda n:None,H); method='pdftotext (default reading order); headings matched to a fixed list; two-column order may interleave'
        else:
            hd={2:'Introduction to the Eatwell Guide',3:'How does it work? | Fruit and vegetables',4:'Starchy carbohydrates | Dairy and alternatives',5:'Beans, pulses, fish, eggs, meat and other proteins',6:'Foods high in fat, salt and sugars | Hydration',7:'Food labelling | Saturated fat',8:'Sugar | Salt',9:'Healthy weight | Supplements',10:'Summary table by food group'}
            full,u=pdf_units(path,set(range(2,11)),hd.get); method='pdftotext (default reading order); plate graphic pages 1 and 11 and contact page 12 not chunked'
    elif sid.startswith('pmc'):
        full,u,root=jats(path); method='JATS XML parse (abstract and body paragraphs; tables, figures, references and back matter excluded)'
        S[sid]=jats_meta(root,sid[3:],PMC[sid[3:]])
    elif sid=='us-fda-nutrition-label':
        full,u=fda(path); method='HTML parse of main article element; image content not extracted'
    else:
        full,u=medline(path); method='web service XML FullSummary field, markup removed'; merge=True
    open(os.path.join(RAG,'extracted_text',sid+'.txt'),'w',encoding='utf-8',newline='').write(full)
    u=[x for x in u if not re.match(r'(conflicts? of interest|funding|acknowledge?ments?|authors?.? contributions?|data availability|institutional review|informed consent|ethic)',(x[1] or '').split(' > ')[-1].lstrip('0123456789. '),re.I)]
    u=[x for x in u if not x[3].startswith(('A D U LT S AG ES','A D ULTS AGES'))]
    u=[(x[0],'Abstract',x[2]+' ('+x[1].split(' > ')[-1].rstrip(':')+')',x[3]) if (x[1] or '').startswith('Abstract > ') else x for x in u]
    ch=chunk(u,merge)
    with open(os.path.join(RAG,'chunks',sid+'.jsonl'),'w',encoding='utf-8',newline='\n') as f:
        for i,c in enumerate(ch,1):
            f.write(json.dumps(dict(document_id=sid,chunk_id='%s-c%04d'%(sid,i),source_id=sid,page_number=c['page'],section_heading=c['head'],
              paragraph_reference='; '.join(c['refs']),original_text=c['text'],extraction_method=method,scope_flag=flags(c['text'],c['head'])),ensure_ascii=False)+'\n')
    r=dict(source_id=sid,**S[sid],download_url=url,retrieval_date=TODAY,page_count=pages,checksum='sha256:'+hashlib.sha256(raw).hexdigest(),
      original_file=os.path.relpath(path,RAG).replace('\\','/'),chunk_count=len(ch))
    records.append(r)
    sizes=[wc(c['text']) for c in ch]
    print(sid,r['publication_date'],len(ch),'words med',sorted(sizes)[len(sizes)//2],'min',min(sizes),'max',max(sizes),'small',sum(s<60 for s in sizes),'flagged',sum(bool(flags(c['text'],c['head'])) for c in ch),'md5',hashlib.md5(raw).hexdigest()[:8])
json.dump(records,open(os.path.join(RAG,'source_registry','sources.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=2)

NC='Excluded by project licence rules (NC/ND/unclear). Not downloaded or stored.'
rej=[
 ('ICMR-NIN Dietary Guidelines for Indians 2024','https://www.nin.res.in/',NC+' URL is the publisher home page; licence not re-verified in this run.'),
 ('ICMR-NIN nutrient requirement reports','https://www.nin.res.in/',NC+' Publisher home page only; licence not re-verified.'),
 ('Indian Food Composition Tables 2017','https://www.nin.res.in/',NC+' Publisher home page only; licence not re-verified.'),
 ('Indian Nutrient Databank (INDB)',None,NC+' Official URL not verified in this run.'),
 ('WHO nutrition material under CC BY-NC-SA','https://www.who.int/',NC+' Publisher home page only.'),
 ('NIH Office of Dietary Supplements fact sheets (incl. B12, iron)','https://ods.od.nih.gov/','Site answered HTTP 403 with a bot challenge to robots.txt, API page and policy pages; not bypassed. Licence not verified, nothing stored.'),
 ('PMC OA web service (oa.fcgi)','https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi','HTTP 404. PMC cloud bucket and E-utilities used instead (not a content rejection).'),
]
json.dump([dict(title=t,url=u,reason=r,recorded_date=TODAY) for t,u,r in rej],open(os.path.join(RAG,'source_registry','rejected.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=2)
