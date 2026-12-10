"""Build only the newly approved ASC review catalogue; never write live data."""
import hashlib, io, json, re, zipfile
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import quote
from openpyxl import load_workbook
from PIL import Image
from collections import Counter

SOURCE = 'a30b797c8dc222c4ec1c09f6ab23d58325509fd9'
FILES = {
 'Get_Wired_Car_Aerials_Store_Upload (2).zip': ('e5eb57b4838a962ca5862035b6807c940528917f', 12712476),
 'Get_Wired_Automotive_Globes_Store_Upload (2).zip': ('a9c6e92f749e90a6ee9b9b02eabd1537fb7e7c68', 25643733),
 'ASC_Fuel_Pumps_Revision2_Part1.zip': ('cc2e268fa6c837702c6f7a65c2b4f3817ea84a6c', 16614254),
 'ASC_Fuel_Pumps_Revision2_Part2.zip': ('87640211a57f2e31ecbdeaacde6bb3ccab446c31', 17970766),
}
PRICE = 'Price On Request due to Limited Stock and Availability'
EXPECTED = {'Car Aerials':78,'Automotive Globes':158,'Fuel Pumps':129}
APPROVED = {'Car Aerials':77,'Automotive Globes':155,'Fuel Pumps':122}
def clean(v):
    return str(v).strip() if v is not None else ''
def read_source(local=None):
    members={}
    for name,(digest,size) in FILES.items():
        if local is None:
            url='https://raw.githubusercontent.com/getwiredautoworx-max/get-wired-autoworx-store/'+SOURCE+'/suppliers/ASC/'+quote(name)
            with urlopen(Request(url,headers={'User-Agent':'Get-Wired-Preview/1.0'}),timeout=90) as response:
                b=response.read(size+1)
        else:
            b=(Path(local)/name).read_bytes()
        assert len(b)==size and hashlib.sha1(('blob %d\0'%len(b)).encode()+b).hexdigest()==digest, name
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            assert z.testzip() is None
            for info in z.infolist():
                if info.is_dir(): continue
                p=Path(info.filename)
                assert len(p.parts) in (2,3) and p.parts[0] in EXPECTED and '..' not in p.parts and '\\' not in info.filename
                assert p.suffix.lower() in ('.png','.xlsx') and info.filename not in members and info.file_size<20_000_000
                members[info.filename]=z.read(info)
    return members
def project(members,out):
    out=Path(out)
    images={k for k in members if k.endswith('.png')}
    used=set(); ids=set(); codes=set(); hashes=set(); rows=[]; counts=Counter(); held=Counter()
    for n,b in members.items():
        if not n.endswith('.xlsx'): continue
        category=n.split('/')[0]
        wb=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
        raw=list(wb['Store Upload'].values); hdr=raw[2]
        cross={clean(r[0]):clean(r[1]) for r in list(wb['SKU Cross-Reference'].values)[2:] if r[0]}
        for values in raw[3:]:
            if not values[0]: continue
            d=dict(zip(hdr,values)); sku=clean(d['Get Wired SKU']); code=cross[sku]
            assert re.fullmatch(r'GW(?:CA|AG|FP)-\d{3}',sku) and sku not in ids and code and code not in codes
            ids.add(sku); codes.add(code); counts[category]+=1
            path=category+'/'+clean(d['Image Path'])
            assert path==category+'/Images/'+sku+'.png' and path in images and path not in used
            used.add(path); img=members[path]; h=hashlib.sha256(img).hexdigest(); assert h not in hashes; hashes.add(h)
            with Image.open(io.BytesIO(img)) as im:
                assert im.size==(800,800) and im.mode=='RGBA'; im.verify()
            with Image.open(io.BytesIO(img)) as im:
                low,high=im.getchannel('A').getextrema(); assert low==0 and high>0
            assert d['Selling Price'] is None and d['Stock Quantity'] is None and d['Price Display']==PRICE and d['Availability Status']=='Confirmation Required'
            status=d['Verification Status']
            if status=='Review Required': held[category]+=1; continue
            assert status=='Verified'
            # Private cross-reference never enters the public payload. Standard bulb types may
            # coincide with a supplier code; remove the literal code conservatively from text.
            def safe(v):
                v=clean(v)
                v=re.sub(r'(?<!\w)'+re.escape(code)+r'(?!\w)','',v,flags=re.I)
                return re.sub(r'\s+',' ',v).strip(' ,;')
            title=safe(d['Product Name']); desc=safe(d['Product Description'])
            assert title and desc
            specs={k:safe(d.get(k)) for k in ('Technical Specifications','Dimensions','Voltage','Wattage') if safe(d.get(k))}
            fit={k:safe(d.get(k)) for k in ('Vehicle Make','Vehicle Model','Vehicle Year Range','Engine Compatibility') if safe(d.get(k))}
            relative='assets/new-parts/'+sku+'.webp'
            target=out/relative; target.parent.mkdir(parents=True,exist_ok=True)
            with Image.open(io.BytesIO(img)) as im: im.save(target,'WEBP',quality=88,method=4)
            with Image.open(target) as im: assert im.size==(800,800); im.verify()
            rows.append({'publicSku':sku,'category':category,'subcategory':safe(d['Subcategory']),'title':title,'description':desc,'brand':safe(d['Brand']),'specifications':specs,'fitment':fit,'imageUrl':relative,'priceDisplay':PRICE,'availabilityDisplay':'Availability to confirm','warranty':'Product specific warranty'})
        wb.close()
    assert dict(counts)==EXPECTED and len(used)==len(images)==365 and used==images
    assert len(rows)==354 and dict(Counter(r['category'] for r in rows))==APPROVED and sum(held.values())==11
    assert len(ids)==len(codes)==365
    data={'records':sorted(rows,key=lambda r:r['publicSku'])}
    dest=out/'assets/new-parts-review.json'; dest.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    assert all((out/r['imageUrl']).is_file() for r in rows)
    return {'source_records':365,'review_records':354,'withheld':11,'categories':APPROVED,'catalogue_sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}

def integrate(out,summary):
    out=Path(out)
    page=Path(__file__).with_name('new-parts-preview.html').read_text(encoding='utf-8')
    (out/'new-parts-preview.html').write_text(page,encoding='utf-8')
    links='<nav aria-label="New parts categories" style="display:flex;flex-wrap:wrap;gap:10px;padding:12px;background:#08223a"><a style="color:white" href="new-parts-preview.html?category=Car%20Aerials">Car Audio › Aerials (77)</a><a style="color:white" href="new-parts-preview.html?category=Automotive%20Globes">Auto Electrical › Automotive Globes (155)</a><a style="color:white" href="new-parts-preview.html?category=Fuel%20Pumps">Auto Electrical › Fuel Pumps (122)</a></nav>'
    # Add links to established customer preview, preserving all existing audio routes.
    for filename in ('owner-preview.html','preview-category.html','preview-audio.html','index-new.html'):
        f=out/filename
        h=f.read_text(encoding='utf-8')
        h,n=re.subn(r'(<body\b[^>]*>)',lambda m:m.group(0)+links,h,count=1,flags=re.I)
        assert n==1,filename
        f.write_text(h,encoding='utf-8')
    # The old empty ASC sample and obsolete pilot are replaced, not revived.
    for name,category in [('preview-asc-sample.html','Car%20Aerials'),('preview-auto-electrical.html','Automotive%20Globes')]:
        (out/name).write_text('<!doctype html><meta name="robots" content="noindex,nofollow"><meta http-equiv="refresh" content="0;url=new-parts-preview.html?category='+category+'"><a href="new-parts-preview.html?category='+category+'">Browse parts</a>',encoding='utf-8')
    marker=out/'qa-build-result.json'
    m=json.loads(marker.read_text()); assert m['products']==619 and m['preview_only'] is True
    m['new_parts']=summary; marker.write_text(json.dumps(m),encoding='utf-8')
    print('NEW_PARTS_PREVIEW_PASS',json.dumps(summary,sort_keys=True),flush=True)
if __name__=='__main__':
    import sys
    out=Path('stocked-preview')
    integrate(out,project(read_source(sys.argv[1] if len(sys.argv)>1 else None),out))
