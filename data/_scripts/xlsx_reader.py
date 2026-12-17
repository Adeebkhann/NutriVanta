import zipfile,re,xml.etree.ElementTree as ET
NS='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
def load(path):
    z=zipfile.ZipFile(path)
    ss=[]
    for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall(NS+'si'):
        ss.append(''.join(t.text or '' for t in si.iter(NS+'t')))
    wb=ET.fromstring(z.read('xl/workbook.xml'))
    rels={r.get('Id'):r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    sheets={}
    for s in wb.iter(NS+'sheet'):
        t=rels[s.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')]
        t=t.lstrip('/'); t=t if t.startswith('xl/') else 'xl/'+t
        rows=[]
        for r in ET.fromstring(z.read(t)).iter(NS+'row'):
            d={}
            for c in r.findall(NS+'c'):
                col=re.match(r'[A-Z]+',c.get('r')).group(0)
                v=c.find(NS+'v')
                if c.get('t')=='s' and v is not None: val=ss[int(v.text)]
                elif c.get('t')=='inlineStr': val=''.join(x.text or '' for x in c.iter(NS+'t'))
                else: val=v.text if v is not None else ''
                d[col]=val
            rows.append(d)
        sheets[s.get('name')]=rows
    return sheets
