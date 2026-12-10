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
result=[]; rejected=[]; margin_review=[]
for p in original:
    k=key(p['brand'],p['modelNumber']); d=rows[k]
    r=d['Supplier RRP (Incl)']; cost=d['Dealer Cost (Excl)']
    if not isinstance(r,(int,float)) or r<=0:
        rejected.append((k,'missing RRP')); continue
    r=money(r)
    old_price=money(r*(Decimal('.95') if r>1000 else Decimal(1)))
    # Preserve the previously approved product scope and validate the old immutable proof
    # against its historical prices, before applying the new owner-authorised policy.
    if old_price < Decimal(str(cost))*Decimal('1.15'):
        rejected.append((k,'below historical cost floor')); continue
    price,discount=policy.planetworld_price(r)
    if price < Decimal(str(cost))*Decimal('1.15'):
        margin_review.append(k) # private QA log; preview is non-transactional
    q={f:p[f] for f in ('brand','title','modelNumber','component','description','technicalSpecifications','imageUrl') if f in p}
    q.update(reviewPrice=float(price),recommendedPrice=float(r),discountPercent=discount,availabilityDisplay='Availability to confirm')
    if k==('kicker','46kw16400'): q.update(unit='roll',description='Kicker 16 AWG speaker wire, sold as a complete roll.')
    if k==('kicker','kw16400p/m'): q.update(unit='metre',description='Kicker 16 AWG speaker wire, sold per metre.')
    if proof:
        assert money(p['reviewPrice'])==old_price and money(p['recommendedPrice'])==r and p['discountPercent']==(5 if r>1000 else 0), ('Approved price changed',k)
    q=policy.project_product(p,q)
    assert q.get('imageUrl'), ('Missing or unsafe approved product image',k)
    result.append(q)
assert len(result)==619,(len(result),rejected)
from collections import Counter
discount_counts=Counter(p['discountPercent'] for p in result)
assert sum(discount_counts.values())==619
assert all((money(p['reviewPrice']),p['discountPercent'])==policy.planetworld_price(p['recommendedPrice']) for p in result)
print('PLANETWORLD_PRICE_TIERS',dict(discount_counts),'PRIVATE_MARGIN_REVIEW_COUNT',len(margin_review), 'MODELS', margin_review,flush=True)
if proof: assert not rejected, 'Previously approved snapshot row rejected'
assert len({key(p['brand'],p['modelNumber']) for p in result})==619
assert {p['modelNumber']:p['reviewPrice'] for p in result if p.get('unit')}=={'46KW16400':5039.10,'KW16400p/m':99.0}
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
.gw-rrp{color:#334155!important;font-size:14px!important;font-weight:600!important;margin:6px 0;opacity:1!important}.gw-saving{color:#9f1239;font-weight:800}
html body article.product,html body article.audioProduct,html body #detailContent .infoBlock,html body article.card{background:#fff!important;color:#172b3e!important}
html body article.product .productDescription,html body article.audioProduct .productDescription,html body #detailContent .productDescription,html body #detailContent .infoBlock p,html body article.card details,html body article.product [data-product-description]{color:#172b3e!important;font-size:16px!important;font-weight:500!important;line-height:1.6!important;opacity:1!important;letter-spacing:normal!important;text-align:left!important;white-space:normal!important}
html body article.product .productDescription,html body article.audioProduct .productDescription{display:block!important;max-height:none!important;-webkit-line-clamp:unset!important;overflow:visible!important}
html body article.product .productBrand,html body article.product .productFitment,html body article.audioProduct .muted,html body article.product .meta,html body article.card .note{color:#334155!important;opacity:1!important;font-size:14px!important;line-height:1.5!important}
html body article.product .productModel,html body article.audioProduct h3,html body article.card h2{color:#132b45!important;font-weight:800!important;line-height:1.35!important}
html body article.product .productPrice,html body article.audioProduct .productPrice,html body #detailContent .productPrice,html body article.card .price{color:#07517c!important;font-size:23px!important;font-weight:800!important;opacity:1!important}
html body article.product .productSpecs,html body article.product .productSpecs *,html body article.product .technicalSpecs,html body article.product .technicalSpecs *,html body article.product .specList,html body article.product .specList *{color:#172b3e!important;opacity:1!important;font-size:15px!important;line-height:1.5!important}
@media(max-width:700px){html body article.product .productDescription,html body article.audioProduct .productDescription,html body #detailContent .infoBlock p,html body article.card details{font-size:15px!important}html body article.product .productPrice,html body article.audioProduct .productPrice,html body article.card .price{font-size:19px!important}}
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
        h=h.replace("price.textContent='Price On Request';","price.textContent=p.priceDisplay||'Price On Request';if(p.discountPercent>0){const saving=document.createElement('p');saving.className='gw-rrp';saving.textContent='RRP R'+p.recommendedPrice.toFixed(2)+' · Save '+p.discountPercent+'%';body.append(saving)}")
    if f.name=='preview-audio.html':
        h=h.replace('function audioPriceLabel(p){','function audioPriceLabel(p){if(p.priceDisplay)return p.priceDisplay;')
    if f.name=='preview-audio-brand.html':
        h=h.replace('No products are currently listed. Browse product types to see the empty store layout.','Browse available product types.')
    if f.name=='index-new.html':
        # Display pricing independently of stock/orderability. Keep priceVerified false
        # for checkout gating and only use the approved review data on preview products.
        assert "const audioProducts=gwPreviewAudioRows" in h
        old="description:p.description,price:null,stock_quantity:0,image_url:p.imageUrl"
        assert h.count(old)==2, 'Both audio projections must preserve advertised prices'
        h=h.replace(old,"description:p.description,price:p.reviewPrice??null,priceDisplay:p.priceDisplay||'',recommendedPrice:p.recommendedPrice??null,discountPercent:p.discountPercent||0,brand:p.brand,stock_quantity:0,image_url:p.imageUrl")
        anchor='function priceVerified(p){'
        assert anchor in h
        h=h.replace(anchor,"function advertisedPrice(p){return p&&p.ownerPreviewOnly&&p.priceDisplay?p.priceDisplay:priceVerified(p)?money(p.price):'Price On Request'}"+anchor,1)
        h=h.replace("verified?money(p.price):'Price On Request'","esc(advertisedPrice(p))")
        h=h.replace("priceVerified(p)?money(p.price):'Price On Request'","advertisedPrice(p)")
        # Avoid accidental recursion caused by replacing the helper's fallback.
        h=h.replace("p.priceDisplay:advertisedPrice(p)}","p.priceDisplay:priceVerified(p)?money(p.price):'Price On Request'}",1)
        h=h.replace("priceVerified(x)?money(x.price):'Price On Request'","esc(advertisedPrice(x))")
        h=h.replace("const stockLabel=!verified?'Current price must be confirmed'","const stockLabel=!verified?'Availability to confirm'")
        h=h.replace("!verified?'REQUEST PRICE':","!verified?(p.priceDisplay?'CHECK AVAILABILITY':'REQUEST PRICE'):")
        h=h.replace("Price and availability to be confirmed before ordering.","Availability to be confirmed before ordering.")
        h=h.replace("s.model_number||s.model||p.model_number","s.model_number||s.model||s.Model||p.model_number")
        h=h.replace("if(!verified)","if(!verified)") # order gating unchanged
        assert "price:p.reviewPrice??null" in h and "advertisedPrice(p)" in h
    if f.name=='preview-audio.html':
        h=h.replace("then request current pricing and availability. All products display Price On Request.","then browse advertised VAT-inclusive prices and confirm availability. Items without a confirmed catalogue price display Price On Request.")
        h=h.replace("const description=p.description?\"<p class='muted'>\"","const description=p.description?\"<p class='productDescription'>\"")
        h=h.replace("\"<p class='muted'>\"+audioPriceLabel(p)+\"</p>\"","\"<p class='productPrice' data-product-price>\"+safe(audioPriceLabel(p))+\"</p>\"")
        h=h.replace("\"<p class='muted'>\"+audioPriceLabel(p)+\"</p><p class='muted'>\"+\"<p class='muted'>Availability to confirm</p>\"+\" · confirm current price and availability</p>\"","\"<p class='productPrice' data-product-price>\"+safe(audioPriceLabel(p))+\"</p>\"+(p.discountPercent>0?\"<p class='gw-rrp'>RRP R\"+Number(p.recommendedPrice).toFixed(2)+\" · Save \"+p.discountPercent+\"%</p>\":\"\")+\"<p class='muted'>Availability to confirm</p>\"")
        h=h.replace('"Price: Price On Request"','"Price: "+audioPriceLabel(p)')
        h=h.replace("REQUEST PRICE & AVAILABILITY</a>","CHECK AVAILABILITY</a>")
        assert "function audioPriceLabel(p){if(p.priceDisplay)return p.priceDisplay;" in h
    f.write_text(h)
# Same-origin owner iframe needs SAMEORIGIN, not DENY.
(out/'index.html').write_text('<!doctype html><html><head><meta name="robots" content="noindex,nofollow"><meta http-equiv="refresh" content="0;url=owner-preview.html"></head><body><a href="owner-preview.html">Browse Get Wired AutoWorx</a></body></html>')
assert all((out/n).is_file() for n in ['owner-preview.html','index-new.html','preview-category.html','preview-audio.html','preview-audio-brand.html','preview-audio-products.html'])

(out/'_headers').write_text('/*\n  X-Robots-Tag: noindex, nofollow\n  Referrer-Policy: no-referrer\n  X-Content-Type-Options: nosniff\n  X-Frame-Options: SAMEORIGIN\n')
(out/'qa-build-result.json').write_text(json.dumps({'commit':os.environ['GITHUB_SHA'],'result':'PASS','preview_only':True,'products':619,'discounted':discount_counts[5]+discount_counts[10],'unchanged':discount_counts[0],'discount_5':discount_counts[5],'discount_10':discount_counts[10],'pricing_policy':'2026-12-10-vat-inclusive-rrp','catalogue_sha256':hashlib.sha256((out/'catalogue.js').read_bytes()).hexdigest()}))
print('RRP_REVIEW_PASS',len(result),'excluded',rejected)

# Add the newly supplied parts only after the verified 619-product audio build.
import subprocess, sys
subprocess.run([sys.executable, str(Path(__file__).with_name('build-new-parts-preview.py'))], check=True)

# Add exact rand savings after native catalogue integration.
subprocess.run([sys.executable, str(Path(__file__).with_name('add-rand-savings.py'))], check=True)

# Include latest approved policies and a local-only quotation review demo.
# Do not replace the populated approved catalogue or expose production payment endpoints.
control=Path(__file__).resolve().parent
for name in ("terms-and-conditions.html","returns-refunds.html","privacy-policy.html","quote-review-demo.html"):
    text=(control/name).read_text(encoding="utf-8")
    if name=="quote-review-demo.html":
        assert "SAMPLE QUOTATION" in text and "No transaction was made." in text
        assert not any(x in text for x in ("fetch(", "XMLHttpRequest", "supabase.co", "wa.me"))
    else:
        guard="<script>document.addEventListener('submit',function(e){e.preventDefault()},true);</script>"
        text=re.sub(r'<head\\b[^>]*>',lambda m:m.group(0)+guard,text,count=1,flags=re.I)
    (out/name).write_text(text,encoding="utf-8")
owner=out/"owner-preview.html"
html=owner.read_text(encoding="utf-8")
assert "</small></div>" in html
html=html.replace("</small></div>",' <a href="quote-review-demo.html" target="_blank" rel="noopener" style="color:#b5e4ff;font-weight:bold">REVIEW CHECKOUT</a> · <a href="terms-and-conditions.html" target="_blank" rel="noopener" style="color:#b5e4ff">TERMS</a> · <a href="returns-refunds.html" target="_blank" rel="noopener" style="color:#b5e4ff">RETURNS</a></small></div>',1)
owner.write_text(html,encoding="utf-8")
marker=out/"qa-build-result.json"
m=json.loads(marker.read_text())
m["policy_source_commit"]="540c290a323f26000ff5ff7f86532037f49bdafa"
m["quote_review_demo_only"]=True
m["policy_sha256"]={name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in ("terms-and-conditions.html","returns-refunds.html","privacy-policy.html","quote-review-demo.html")}
marker.write_text(json.dumps(m),encoding="utf-8")
print("LATEST_POLICIES_AND_LOCAL_QUOTE_DEMO_INCLUDED",flush=True)
