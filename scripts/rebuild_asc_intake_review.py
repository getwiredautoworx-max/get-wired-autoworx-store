"""Rebuild private-source checks from the exact December intake. No network or store writes."""
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
from PIL import Image
import csv, hashlib, io, json, openpyxl, re, sys

def require(value, message):
    if not value:
        raise ValueError(message)

def audit(root, config, output):
    rows = []
    pins = config['files']
    ids, codes, hashes = set(), set(), set()
    stop = re.compile(r'\b(?:discontinu(?:ed|ation)|production\s+(?:has\s+)?stopped|stopped\s+production|no\s+longer\s+(?:available|manufactured|produced)|obsolete|end[\s-]+of[\s-]+life)\b',re.I)
    for family, rule in config['groups'].items():
        images = {}
        workbook = None
        for name, pin in pins.items():
            if rule['match'] not in name:
                continue
            require(Path(name).name == name, 'Unsafe name')
            raw = (root/name).read_bytes()
            require(len(raw)==pin['size'] and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==pin['sha'], name)
            with ZipFile(io.BytesIO(raw)) as z:
                for entry in z.infolist():
                    if entry.filename.endswith('.xlsx'):
                        require(workbook is None,'Repeated workbook')
                        workbook = openpyxl.load_workbook(io.BytesIO(z.read(entry)),read_only=True,data_only=True)
                    elif entry.filename.lower().endswith('.png'):
                        key=entry.filename
                        photo=z.read(entry)
                        digest=hashlib.sha256(photo).hexdigest()
                        require(key not in images and digest not in hashes, 'Duplicate photo '+key)
                        hashes.add(digest)
                        with Image.open(io.BytesIO(photo)) as im:
                            im.load()
                            require(im.size==(800,800) and im.mode=='RGBA' and im.getchannel('A').getextrema()[0]==0 and im.getchannel('A').getextrema()[1]>0,key)
                        images[key]=digest
        values=list(workbook['Store Upload'].values)
        cross={r[0]:r for r in workbook['SKU Cross-Reference'].values if re.fullmatch(r'GW[A-Z]+-\d{3}',str(r[0]))}
        require(len(cross)==rule['source'],family)
        reasons=Counter()
        for v in values[3:]:
            if not v[0]:
                continue
            row=dict(zip(values[2],v))
            ref=row['Get Wired SKU']
            code=str(cross[ref][1] or '').strip().casefold()
            require(ref not in ids and code and code not in codes,ref)
            ids.add(ref)
            codes.add(code)
            require(row['Selling Price'] is None and row['Stock Quantity'] is None and row['Price Display']=='Price On Request due to Limited Stock and Availability' and row['Availability Status']=='Confirmation Required',ref)
            path=row['Image Path']
            digest=''
            if path:
                require(path=='Images/'+ref+'.png',ref)
                matches=[k for k in images if k.endswith('/'+path)]
                require(len(matches)==1,ref)
                digest=images.pop(matches[0])
            reason='candidate'
            if not digest:
                reason='missing_image'
            elif any(stop.search(str(x or '')) for x in list(v)+list(cross[ref][2:])):
                reason='discontinued'
            elif row['Verification Status']!='Verified':
                reason='workbook_review'
            elif int(ref.split('-')[1]) in rule.get('extra',[]):
                reason='additional_hold'
            elif ref in {'GWST-017','GWST-023','GWST-056','GWST-094','GWST-110','GWST-113'}:
                reason='packaging_hold'
            elif ref in {'GWAG-072','GWAG-120'}:
                reason='spec_conflict'
            reasons[reason]+=1
            rows.append((family,ref,reason,digest))
        workbook.close()
        print(family,dict(reasons),flush=True)
        require(not images and sum(reasons.values())==rule['source'],family)
        require(reasons['candidate']+reasons['packaging_hold']+reasons['spec_conflict']==rule['expected'],family)
    require(len(ids)==1257 and len(hashes)==1254,'Source totals')
    with output.open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['family','reference','review_status','intake_png_sha256'])
        w.writerows(sorted(rows))

if __name__=='__main__':
    audit(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_text(encoding='utf8')),Path(sys.argv[3]))
