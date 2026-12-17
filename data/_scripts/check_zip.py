import sys,os,zipfile,hashlib
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from check_extract import F
for ds,z in (('usda_foundation','FoodData_Central_foundation_food_csv_2026-10-29.zip'),('usda_sr_legacy','FoodData_Central_sr_legacy_food_csv_2018-04.zip')):
    Z=zipfile.ZipFile(F('raw_sources',ds,z));m={os.path.basename(n):n for n in Z.namelist() if not n.endswith('/')}
    ex=F('raw_sources',ds,'extracted');bad=[x for x in os.listdir(ex) if x not in m or hashlib.sha256(Z.read(m[x])).digest()!=hashlib.sha256(open(os.path.join(ex,x),'rb').read()).digest()]
    print(ds,len(os.listdir(ex)),'extracted files; differing from zip:',bad)
