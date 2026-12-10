import io,json,zipfile,shutil,re,os,hashlib,importlib.util
from pathlib import Path
from decimal import Decimal,ROUND_HALF_UP
from openpyxl import load_workbook
policy_spec=importlib.util.spec_from_file_location('stocked_policy',Path(__file__).with_name('stocked-preview-policy.py'))
policy=importlib.util.module_from_spec(policy_spec)
policy_spec.loader.exec_module(policy)
src=Path('source/suppliers/Planetworld')
review=Path('review-artifact')
out=Path('stocked-preview')
if out.exists(): shutil.rmtree(out)
out.mkdir()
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
primary_path=review/'assets/audio-catalogue-primary-preview.json'
original=json.loads(primary_path.read_text())['records']
proof_path=review/'approved-snapshot-proof.json'
proof=json.loads(proof_path.read_text()) if proof_path.is_file() else None
if proof:
    assert proof['source_commit']=='f2686c075a2a11e6b7267bfae41eaef8c9b0cd60' and proof['products']==619 and proof['discounted']==464 and proof['unchanged']==155
    assert proof['safe_primary_sha256']==hashlib.sha256(primary_path.read_bytes()).hexdigest()
    for relative, digest in proof['local_asset_sha256'].items():
        path=review/relative
        assert policy.public_url(relative,local=True)==relative and path.resolve().is_relative_to(review.resolve()) and hashlib.sha256(path.read_bytes()).hexdigest()==digest
    assert len(original)==619
else:
    assert len(original)==626, ('Reproduced review count differs from confirmed baseline',len(original))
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
    if proof:
        assert money(p['reviewPrice'])==price and money(p['recommendedPrice'])==r and p['discountPercent']==q['discountPercent'], ('Approved price changed',k)
    q=policy.project_product(p,q)
    assert q.get('imageUrl'), ('Missing or unsafe approved product image',k)
    result.append(q)
assert len(result)==619 and sum(p['discountPercent']==5 for p in result)==464,(len(result),rejected)
if proof: assert not rejected, 'Previously approved snapshot row rejected'
assert len({key(p['brand'],p['modelNumber']) for p in result})==619
assert {p['modelNumber']:p['reviewPrice'] for p in result if p.get('unit')}=={'46KW16400':5319.05,'KW16400p/m':99.0}
# Preserve local reviewed images and logos. External images remain review references, not verified current stock.
for p in result:
    u=p.get('imageUrl','')
    if u.startswith('assets/'):
        f=review/u
        assert f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(review.resolve()),u
        dest=out/u; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(f,dest)
    elif not u.startswith('https://'): p['imageUrl']=''
for name in ['gw-logo.png','brand-logos/amplified.png','brand-logos/hertz.svg']:
    target=out/'assets'/name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(review/'assets'/name,target)
(out/'catalogue.js').write_text('window.catalogue='+json.dumps(result,ensure_ascii=True).replace('<','\\u003c')+';',encoding='utf8')

# Restore the reviewed multi-page storefront, not the temporary single-page interface.
for f in review.iterdir():
    if f.is_file() and not f.is_symlink() and f.name!='catalogue.js' and f.suffix in ('.html','.js','.css'):
        shutil.copyfile(f,out/f.name)
for asset in (review/'assets').rglob('*'):
    if not asset.is_file() or asset.is_symlink() or not asset.resolve().is_relative_to((review/'assets').resolve()): continue
    relative=asset.relative_to(review/'assets')
    if not policy.allowed_asset(relative): continue
    dest=out/'assets'/relative; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(asset,dest)
# Do not silently delete another worker's approved catalogue; stop if the artifact has unexpected listings.
for name, array_key in policy.EMPTY_JSON.items():
    candidate=review/'assets'/name
    if candidate.is_file():
        source_data=json.loads(candidate.read_text())
        assert not any(source_data.get(k) for k in ('records','products')), ('Additional catalogue requires separate approval',name)
    (out/'assets'/name).write_text(json.dumps({array_key:[]}))
merged=[]
for p in result:
    q=dict(p)
    q['priceDisplay']=f"R{p['reviewPrice']:,.2f} incl. VAT"+(' / '+p['unit'] if p.get('unit') else '')
    merged.append(q)
(out/'assets/audio-catalogue-primary-preview.json').write_text(json.dumps({'records':merged},ensure_ascii=False))
assert len(merged)==619
# Preserve original route hierarchy and use shared styling overrides only.
css="""
:root{--gw-shell-blue:#087fce;--gw-shell-ink:#132b45;--gw-shell-line:#dce5ef}
body{font-family:Arial,Helvetica,sans-serif!important}
.gw-header,.header{box-shadow:0 3px 16px #07182c20!important}
.gw-head,.head{max-width:1440px!important;gap:16px!important}
.gw-logo,.logo{object-fit:contain!important}
.gw-navin,.navin{gap:24px!important}
.heroCard{border-radius:16px!important;box-shadow:0 12px 36px #07182c24!important}
.catWrap,.audioTile,.brandHero,.typeCard,.product{border-radius:12px!important;box-shadow:0 3px 14px #132b4510!important}
.typeCard img,.product img{object-fit:contain!important;background:#fff!important}
.productDetails{text-align:left!important}
.productPrice{font-size:23px!important;font-weight:800!important;color:#075b99!important}
.gw-rrp{color:#63768a;font-size:14px;margin:6px 0}.gw-saving{color:#b91c1c;font-weight:700}
a:focus-visible,button:focus-visible,input:focus-visible{outline:3px solid #0b91eb!important;outline-offset:3px}
@media(max-width:700px){.gw-head,.head{gap:8px!important}.productPrice{font-size:19px!important}.wrap{padding:12px!important}}
"""
(out/'assets/gw-premium-shell.css').write_text(css)
for f in out.glob('*.html'):
    h=f.read_text()
    h=h.replace('</head>','<link rel="stylesheet" href="assets/gw-premium-shell.css"></head>',1)
    # Block all remote application writes before any original page scripts run.
    guard="""<script>(function(){const f=window.fetch.bind(window);window.fetch=(i,o)=>{const m=String(o?.method||i?.method||'GET').toUpperCase();return ['GET','HEAD','OPTIONS'].includes(m)?f(i,o):Promise.reject(new Error('Preview writes disabled'))};const x=XMLHttpRequest.prototype.open;XMLHttpRequest.prototype.open=function(m,...a){if(!['GET','HEAD','OPTIONS'].includes(String(m).toUpperCase()))throw Error('Preview writes disabled');return x.call(this,m,...a)};document.addEventListener('submit',e=>e.preventDefault(),true)})();</script>"""
    h=re.sub(r'<head\b[^>]*>',lambda m:m.group(0)+guard,h,count=1,flags=re.I)
    if f.name=='preview-audio-products.html':
        h=h.replace("price.textContent='Price On Request';","price.textContent=p.priceDisplay||'Price On Request';if(p.discountPercent===5){const saving=document.createElement('p');saving.className='gw-rrp';saving.textContent='RRP R'+p.recommendedPrice.toFixed(2)+' · Save 5%';body.append(saving)}")
    if f.name=='preview-audio.html':
        h=h.replace('function audioPriceLabel(p){','function audioPriceLabel(p){if(p.priceDisplay)return p.priceDisplay;')
    if f.name=='preview-audio-brand.html':
        h=h.replace('No products are currently listed. Browse product types to see the empty store layout.','Browse available product types.')
    f.write_text(h)
# Same-origin owner iframe needs SAMEORIGIN, not DENY.
(out/'index.html').write_text('<!doctype html><html><head><meta name="robots" content="noindex,nofollow"><meta http-equiv="refresh" content="0;url=owner-preview.html"></head><body><a href="owner-preview.html">Browse Get Wired AutoWorx</a></body></html>')
assert all((out/n).is_file() for n in ['owner-preview.html','index-new.html','preview-category.html','preview-audio.html','preview-audio-brand.html','preview-audio-products.html'])

(out/'_headers').write_text('/*\n  X-Robots-Tag: noindex, nofollow\n  Referrer-Policy: no-referrer\n  X-Content-Type-Options: nosniff\n  X-Frame-Options: SAMEORIGIN\n')
(out/'qa-build-result.json').write_text(json.dumps({'commit':os.environ['GITHUB_SHA'],'result':'PASS','preview_only':True,'products':619,'discounted':464,'unchanged':155,'catalogue_sha256':hashlib.sha256((out/'catalogue.js').read_bytes()).hexdigest()}))
print('RRP_REVIEW_PASS',len(result),'excluded',rejected)

# Add the newly supplied parts only after the verified 619-product audio build.
import subprocess, sys
subprocess.run([sys.executable, str(Path(__file__).with_name('build-new-parts-preview.py'))], check=True)
