"""Apply reviewed promotional display prices to the exact cached-audio review release.
No new products, no category moves, no stock/checkout activation, no supplier data in release."""
import hashlib,io,json,os,re,zipfile
from pathlib import Path
H=lambda data:hashlib.sha256(data).hexdigest()
root=Path('stocked-preview')
mf=next(Path('baseline').rglob('release-manifest.json'))
base=mf.parent
manifest=json.loads(mf.read_text())
assert manifest['commit']=='0382726283e2e81211f10742a2839e55e0f97ffe'
assert manifest['products']==3726 and manifest['asc']==3107 and manifest['audio']==619
raw=(base/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes()
assert H(raw)==manifest['zip_sha256']
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    assert set(z.namelist())==set(manifest['files'])
    for n,digest in manifest['files'].items():
        assert not Path(n).is_absolute() and '..' not in Path(n).parts
        data=z.read(n);assert H(data)==digest,n
        if n=='.htaccess':continue
        p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
mapping=json.loads(Path('reviewed-catalogue-transfer/identity-map.json').read_text())
assert len(mapping)==len(set(mapping.values()))==3726
policy=json.loads(Path('festive-opening-deals.json').read_text())
prices=policy['prices']
assert policy['preview_only'] is True and policy['price_subject_to_confirmation'] is True
assert len(prices)==policy['eligible_existing_identities']==224
assert all(re.fullmatch(r'GW-[0-9A-F]{8}',k) and type(v) is int and v>0 for k,v in prices.items())
parts_path=root/'assets/new-parts-review.json'
parts=json.loads(parts_path.read_text())
original=json.loads(parts_path.read_text())
rows=parts['records']
assert len(rows)==len({p['publicSku'] for p in rows})==3107
by={mapping[p['publicSku']]:p for p in rows}
assert len(by)==3107 and set(prices)<=set(by)
quote_path=root/'assets/gw-quotation-catalogue.json'
quote=json.loads(quote_path.read_text());old_quote=json.loads(quote_path.read_text())
assert len(quote)==len({p['public_sku'] for p in quote})==3726
qby={p['public_sku']:p for p in quote}
report=[]
for sku,price in prices.items():
    p=by[sku]
    assert (root/p['imageUrl']).is_file(),sku
    assert p['priceDisplay'].lower().startswith('price on request'),(sku,p['priceDisplay'])
    p['priceDisplay']=f'FESTIVE OPENING DEALS | R{price:,.2f} incl. VAT'
    p['promotion']='Festive Opening Deals'
    p['promotionPrice']=price
    q=qby[sku]
    assert q['display_price'] is None and q['reference']==p['publicSku'],sku
    q['display_price']=price*100
    q['promotion']='Festive Opening Deals'
    report.append(dict(public_sku=sku,reference=p['publicSku'],category_id=p['categoryId'],price=price,image=p['imageUrl'],image_sha256=H((root/p['imageUrl']).read_bytes())))
for old,new in zip(original['records'],rows):
    assert {k:v for k,v in old.items() if k not in ('priceDisplay','promotion','promotionPrice')}=={k:v for k,v in new.items() if k not in ('priceDisplay','promotion','promotionPrice')}
    if mapping[old['publicSku']] not in prices:assert old==new
for old,new in zip(old_quote,quote):
    assert {k:v for k,v in old.items() if k not in ('display_price','promotion')}=={k:v for k,v in new.items() if k not in ('display_price','promotion')}
    if old['public_sku'] not in prices:assert old==new
parts_path.write_text(json.dumps(parts,ensure_ascii=False,separators=(',',':')))
quote_path.write_text(json.dumps(quote,ensure_ascii=False,separators=(',',':')))
# The existing native storefront already renders priceDisplay on cards and details.
# Turn the campaign marker into a small badge, retaining the actual price and quote-only status.
script="""(()=>{const marker='FESTIVE OPENING DEALS | ';function render(){for(const el of document.querySelectorAll('[data-product-price],.productPrice')){if(el.querySelector('.gwFestiveBadge'))continue;const text=el.textContent.trim();if(!text.startsWith(marker))continue;const badge=document.createElement('span');badge.className='gwFestiveBadge';badge.textContent='FESTIVE OPENING DEALS';const price=document.createElement('span');price.textContent=text.slice(marker.length);el.replaceChildren(badge,price);}}function start(){render();new MutationObserver(render).observe(document.body,{childList:true,subtree:true,characterData:true});}if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start,{once:true});else start();})();"""
(root/'assets/gw-festive-deals.js').write_text(script)
style='<style>.gwFestiveBadge{display:block;width:fit-content;max-width:100%;box-sizing:border-box;padding:4px 7px;margin:0 0 5px;border-radius:4px;background:#b91c1c;color:#fff;font-size:11px;font-weight:800;line-height:1.25;white-space:normal}</style>'
home=root/'index-new.html'
s=home.read_text()
assert '</head>' in s and 'gw-festive-deals.js' not in s
home.write_text(s.replace('</head>',style+'<script defer src="assets/gw-festive-deals.js"></script></head>',1))
ui=root/'assets/quotation-ui.js'
s=ui.read_text()
anchor="money(p.display_price)+' indicative · availability to confirm'"
assert anchor in s
s=s.replace(anchor,"(p.promotion?'FESTIVE OPENING DEALS · ':'')+money(p.display_price)+' indicative · price and availability to confirm'",1)
ui.write_text(s)
q=root/'qa-build-result.json';v=json.loads(q.read_text())
v.update(commit=os.environ['GITHUB_SHA'],festive_opening_deals={'count':len(report),'preview_only':True,'price_and_availability_to_confirm':True})
q.write_text(json.dumps(v))
changed={'assets/new-parts-review.json','assets/gw-quotation-catalogue.json','index-new.html','assets/quotation-ui.js','qa-build-result.json'}
for n,digest in manifest['files'].items():
    if n not in changed and n!='.htaccess':assert H((root/n).read_bytes())==digest,n
Path('festive-review.json').write_text(json.dumps({'count':len(report),'records':report},indent=2))
print('FESTIVE_PRICE_OVERLAY_PASS',len(report),'EXACT_EXISTING_PRODUCTS_3726_NO_STOCK_ACTIVATION',flush=True)
