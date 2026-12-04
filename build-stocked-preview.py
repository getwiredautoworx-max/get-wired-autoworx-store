import io,json,zipfile,shutil,re,os,hashlib
from pathlib import Path
from decimal import Decimal,ROUND_HALF_UP
from openpyxl import load_workbook
src=Path('source/suppliers/Planetworld')
review=Path('review-artifact')
out=Path('stocked-preview'); out.mkdir(exist_ok=True)
def money(x): return Decimal(str(x)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
brands={'Focal Car Audio':'Focal','Harness and Trims':'Harness & Trims','JVC Car Audio':'JVC','Kenwood Car Audio':'Kenwood','Pioneer Car Audio':'Pioneer','One':'ONE'}
def key(brand,model): return (brands.get(brand,brand).casefold(),str(model).strip().casefold())
rows={}
def read(b):
    wb=load_workbook(b,read_only=True,data_only=True)
    it=iter(wb['Store_Catalog_Upload'].values); h=next(it)
    for row in it:
        d=dict(zip(h,row))
        if str(d['Publish Status']).strip().casefold()!='active': continue
        k=key(d['Vendor / Brand'],d['Supplier SKU Reference'])
        assert k not in rows,k
        rows[k]=d
    wb.close()
with zipfile.ZipFile(src/'get-wired-autoworx-car-audio-all-11-brands-in-stock.zip') as z:
    assert len(z.namelist())==11
    for n in z.namelist(): read(io.BytesIO(z.read(n)))
read(src/'get-wired-autoworx-kicker-dec-feb-promo-final.xlsx')
assert len(rows)==693
original=json.loads((review/'assets/audio-catalogue-primary-preview.json').read_text())['records']
assert len(original)==626
result=[]; rejected=[]
for p in original:
    k=key(p['brand'],p['modelNumber']); d=rows[k]
    r=d['Supplier RRP (Incl)']; cost=d['Dealer Cost (Excl)']
    if not isinstance(r,(int,float)) or r<=0:
        rejected.append((k,'missing RRP')); continue
    r=money(r); price=money(r*(Decimal('.95') if r>1000 else Decimal(1)))
    if price < Decimal(str(cost))*Decimal('1.15'):
        rejected.append((k,'below cost')); continue
    q={f:p[f] for f in ('brand','title','modelNumber','component','description','technicalSpecifications','imageUrl') if f in p}
    q.update(reviewPrice=float(price),recommendedPrice=float(r),discountPercent=5 if r>1000 else 0,availabilityDisplay='Availability to confirm')
    if k==('kicker','46kw16400'): q.update(unit='roll',description='Kicker 16 AWG speaker wire, sold as a complete roll.')
    if k==('kicker','kw16400p/m'): q.update(unit='metre',description='Kicker 16 AWG speaker wire, sold per metre.')
    result.append(q)
assert len(result)==619 and sum(p['discountPercent']==5 for p in result)==464,(len(result),rejected)
assert len({key(p['brand'],p['modelNumber']) for p in result})==619
assert {p['modelNumber']:p['reviewPrice'] for p in result if p.get('unit')}=={'46KW16400':5319.05,'KW16400p/m':99.0}
# Preserve local reviewed images and logos. External images remain review references, not verified current stock.
for p in result:
    u=p.get('imageUrl','')
    if u.startswith('assets/'):
        f=review/u
        assert f.is_file() and f.resolve().is_relative_to(review.resolve()),u
        dest=out/u; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(f,dest)
    elif not u.startswith('https://'): p['imageUrl']=''
for name in ['gw-logo.png','brand-logos/amplified.png','brand-logos/hertz.svg']:
    target=out/'assets'/name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(review/'assets'/name,target)
(out/'catalogue.js').write_text('window.catalogue='+json.dumps(result,ensure_ascii=True).replace('<','\\u003c')+';',encoding='utf8')
shutil.copyfile('preview-control/preview-stocked.html',out/'index.html')
(out/'_headers').write_text('/*\n  X-Robots-Tag: noindex, nofollow\n  Referrer-Policy: no-referrer\n  X-Content-Type-Options: nosniff\n  X-Frame-Options: DENY\n')
(out/'qa-build-result.json').write_text(json.dumps({'commit':os.environ['GITHUB_SHA'],'result':'PASS','preview_only':True,'products':619,'discounted':464,'unchanged':155,'catalogue_sha256':hashlib.sha256((out/'catalogue.js').read_bytes()).hexdigest()}))
print('RRP_REVIEW_PASS',len(result),'excluded',rejected)
