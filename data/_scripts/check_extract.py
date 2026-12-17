"""Independent checker extraction. Usage: python -I _scripts/check_extract.py <mode> ..."""
import json,sys,re,csv,hashlib,zipfile,os
import xml.etree.ElementTree as ET
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F=lambda *p: os.path.join(ROOT,'food',*p)
NS='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
XLSX=F('raw_sources','cofid','McCance_Widdowsons_Composition_of_Foods_Integrated_Dataset_2021..xlsx')

def cofid_sheets(names):
    z=zipfile.ZipFile(XLSX)
    ss=[''.join(t.text or '' for t in si.iter(NS+'t')) for si in ET.fromstring(z.read('xl/sharedStrings.xml'))]
    wb=ET.fromstring(z.read('xl/workbook.xml'))
    rels={r.get('Id'):r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    out={}
    for s in wb.iter(NS+'sheet'):
        n=s.get('name')
        if n not in names: continue
        t=rels[s.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')].lstrip('/')
        if not t.startswith('xl/'): t='xl/'+t
        rows=[]
        for row in ET.fromstring(z.read(t)).iter(NS+'row'):
            d={}
            for c in row.findall(NS+'c'):
                col=re.match(r'[A-Z]+',c.get('r')).group()
                v=c.find(NS+'v'); ty=c.get('t')
                if ty=='s': val=ss[int(v.text)]
                elif ty=='inlineStr': val=''.join(x.text or '' for x in c.iter(NS+'t'))
                else: val=v.text if v is not None else None
                d[col]=val
            rows.append(d)
        out[n]=rows
    return out

def usda(ds,ids):
    d=F('raw_sources',ds,'extracted')
    def rd(n): return csv.DictReader(open(os.path.join(d,n),encoding='utf-8-sig',newline=''))
    nut={r['id']:r for r in rd('nutrient.csv')}
    foods={r['fdc_id']:r for r in rd('food.csv') if r['fdc_id'] in ids}
    fn={i:[] for i in ids}
    for r in rd('food_nutrient.csv'):
        if r['fdc_id'] in fn:
            n=nut.get(r['nutrient_id'],{})
            r['name']=n.get('name');r['unit']=n.get('unit_name');fn[r['fdc_id']].append(r)
    return foods,fn
