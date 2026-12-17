"""Download the approved RAG documents (unchanged bytes). Run: python -I rag_download.py"""
import os,time,urllib.request,hashlib
RAG=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','rag')
S3='https://pmc-oa-opendata.s3.amazonaws.com/'
DOCS={
 'us-dga-2025-2030':('DGA.pdf','https://www.realfood.gov/documents/DGA.pdf'),
 'us-dga-2020-2025':('Dietary_Guidelines_for_Americans_2020-2025.pdf','https://www.dietaryguidelines.gov/sites/default/files/2020-12/Dietary_Guidelines_for_Americans_2020-2025.pdf'),
 'uk-eatwell-booklet':('Eatwell_Guide_booklet_2018v4.pdf','https://assets.publishing.service.gov.uk/media/5ba8a50540f0b605084c9501/Eatwell_Guide_booklet_2018v4.pdf'),
 'us-fda-nutrition-label':('how-understand-and-use-nutrition-facts-label.html','https://www.fda.gov/food/nutrition-facts-label/how-understand-and-use-nutrition-facts-label'),
 'us-medlineplus-vegetarian':('medlineplus_wsearch_vegetarian_diet.xml','https://wsearch.nlm.nih.gov/ws/query?db=healthTopics&term=vegetarian+diet&retmax=1'),
}
for p in '10989233 10989235 10845895 10619389 10870973 5188422 10417564 8537570 10755415 13053941'.split():
    DOCS['pmc'+p]=('PMC%s.1.xml'%p,S3+'PMC%s.1/PMC%s.1.xml'%(p,p))
    DOCS_META=S3+'PMC%s.1/PMC%s.1.json'%(p,p)
for sid,(fn,url) in DOCS.items():
    d=os.path.join(RAG,'original_documents',sid); os.makedirs(d,exist_ok=True)
    path=os.path.join(d,fn)
    if os.path.exists(path): continue
    time.sleep(2)
    r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'edu-research-fetch/1.0'}),timeout=300)
    b=r.read(); open(path,'wb').write(b)
    print(sid,r.status,r.headers.get('Content-Type'),len(b),b[:60])
