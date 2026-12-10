"""Read the exact two uploaded fuse ZIPs; preserve original source and omit four review exceptions."""
import hashlib,io,json,re,zipfile
from pathlib import Path
from collections import Counter
from urllib.request import Request,urlopen
from urllib.parse import quote
from openpyxl import load_workbook
from PIL import Image
SOURCE='1a373ec427c21902e46e76ace050d8f3310880df'
FILES={'ASC_Automotive_Fuses_Part1 github upload.zip':('006bed3ff4da83dd3aefdcf010b6847c2dfc5597',24619470),'ASC_Automotive_Fuses_Part2 github upload.zip':('8b5bc5605de798f6cf7360823e462875976de3a6',24652585)}
HELD={'GWAF-001','GWAF-060','GWAF-061','GWAF-187'}
CATEGORY='Automotive Fuses & Circuit Protection'
COUNTS={'Fuse Links & Main Fuses':69,'Standard Blade Fuses':29,'Mini Blade Fuses':19,'Fuse Assortments & Sets':12,'Glass & Ceramic Fuses':11,'Fuse Holders':11,'Circuit Breakers & Fuse Breakers':10,'Fuse Boxes':8,'3-Pin Blade Fuses':5,'Maxi Fuses':5,'Bakelite Fuses':4}
PRICE='Price On Request due to Limited Stock and Availability'
def clean(v):return str(v).strip() if v is not None else ''
def read(local=None):
    members={}
    for i,(name,(digest,size)) in enumerate(FILES.items(),1):
        if local:
            raw=(Path(local)/('ASC_Automotive_Fuses_Part%d.zip'%i)).read_bytes()
        else:
            with urlopen(Request('https://raw.githubusercontent.com/getwiredautoworx-max/get-wired-autoworx-store/'+SOURCE+'/suppliers/ASC/'+quote(name),headers={'User-Agent':'Get-Wired-Preview/1.0'}),timeout=90) as res:raw=res.read(size+1)
        assert len(raw)==size and hashlib.sha1(('blob %d\0'%len(raw)).encode()+raw).hexdigest()==digest
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            assert z.testzip() is None
            for f in z.infolist():
                if f.is_dir():continue
                path=Path(f.filename)
                assert not path.is_absolute() and '..' not in path.parts and '\\' not in f.filename
                if path.suffix.lower()=='.txt':continue
                assert path.parts[0]=='Automotive Fuses' and path.suffix.lower() in ('.xlsx','.png') and f.filename not in members and f.file_size<20_000_000
                members[f.filename]=z.read(f)
    return members
def project(out,members):
    out=Path(out); workbooks=[n for n in members if n.endswith('.xlsx')];assert len(workbooks)==1
    wb=load_workbook(io.BytesIO(members[workbooks[0]]),read_only=True,data_only=True)
    vals=list(wb['Store Upload'].values);cross={clean(r[0]):clean(r[1]) for r in list(wb['SKU Cross-Reference'].values)[3:] if r[0]}
    assert len(cross)==187 and len(set(cross.values()))==187 and all(cross.values())
    rows=[];seen=set();used=set();hashes=set()
    for v in vals[3:]:
        if not v[0]:continue
        d=dict(zip(vals[2],v));sku=clean(d['Get Wired SKU']);code=cross[sku]
        assert re.fullmatch(r'GWAF-\d{3}',sku) and sku not in seen;seen.add(sku)
        assert d['Main Category']=='Auto Electrical Spares' and d['Category']==CATEGORY
        assert d['Selling Price'] is None and d['Stock Quantity'] is None and d['Price Display']==PRICE and d['Availability Status']=='Confirmation Required'
        if sku=='GWAF-187':
            assert not d['Image Path'] and d['Verification Status']=='Review Required';continue
        path='Automotive Fuses/'+clean(d['Image Path'])
        assert path=='Automotive Fuses/Images/'+sku+'.png' and path in members and path not in used
        used.add(path);raw=members[path];digest=hashlib.sha256(raw).hexdigest();assert digest not in hashes;hashes.add(digest)
        with Image.open(io.BytesIO(raw)) as im:
            assert im.mode=='RGBA' and im.size==(800,800)
            im.verify()
        # PNG verification must precede decoding; reopen to inspect alpha pixels.
        with Image.open(io.BytesIO(raw)) as im:
            lo,hi=im.getchannel('A').getextrema()
            assert lo==0 and hi>0
        if sku in HELD:continue
        assert d['Verification Status']=='Verified'
        def safe(v):
            v=clean(v);v=re.sub(r'(?<!\w)'+re.escape(code)+r'(?!\w)','',v,flags=re.I)
            v=re.sub(r'Accessories Spares Centre(?: \(Pty\) Ltd)?','',v,flags=re.I)
            return re.sub(r'\s+',' ',v).strip(' ,;')
        title=safe(d['Product Name']);desc=safe(d['Product Description']);assert title and desc
        specs={k:safe(d.get(k)) for k in ('Technical Specifications','Dimensions','Voltage','Wattage','Product Type') if safe(d.get(k))}
        fit={k:safe(d.get(k)) for k in ('Vehicle Make','Vehicle Model','Vehicle Year Range','Engine Compatibility') if safe(d.get(k))}
        rel='assets/new-parts/'+sku+'.webp';target=out/rel;target.parent.mkdir(parents=True,exist_ok=True)
        with Image.open(io.BytesIO(raw)) as im:im.save(target,'WEBP',quality=88,method=4)
        with Image.open(target) as im:assert im.size==(800,800);im.verify()
        rows.append({'publicSku':sku,'category':CATEGORY,'subcategory':d['Subcategory'],'title':title,'description':desc,'brand':safe(d['Brand']),'specifications':specs,'fitment':fit,'imageUrl':rel,'priceDisplay':PRICE,'availabilityDisplay':'Availability to confirm','warranty':'Product specific warranty'})
    wb.close()
    assert len(seen)==187 and seen==set(cross) and len(used)==186 and used=={n for n in members if n.endswith('.png')}
    assert len(rows)==183 and Counter(p['subcategory'] for p in rows)==COUNTS
    assert not HELD.intersection(p['publicSku'] for p in rows)
    print('FUSES_SOURCE_AND_IMAGE_GATE_PASS',len(rows),'withheld',len(HELD),flush=True)
    return rows
