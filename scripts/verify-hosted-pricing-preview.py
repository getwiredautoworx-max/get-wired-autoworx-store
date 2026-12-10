"""Read-only check of exact already-deployed storefront. Does not build or publish."""
import hashlib,json,re
from decimal import Decimal,ROUND_HALF_UP
from urllib.request import urlopen,Request
from urllib.parse import urlsplit
BASE='https://8985c68c.get-wired-autoworx-store.pages.dev'
def read(path):
    with urlopen(Request(BASE+'/'+path,headers={'User-Agent':'GetWired-hosted-verification/1.0'}),timeout=30) as r:
        assert urlsplit(r.geturl()).netloc==urlsplit(BASE).netloc
        data=r.read(15_000_001)
        assert 0<len(data)<=15_000_000,(path,len(data))
        return data
marker=json.loads(read('qa-build-result.json'))
assert marker['commit']=='9e0820272a3a2ad5c3cd8f24e234431dedbed551' and marker['preview_only'] is True
catalogue=read('catalogue.js')
assert hashlib.sha256(catalogue).hexdigest()==marker['catalogue_sha256']
primary=json.loads(read('assets/audio-catalogue-primary-preview.json'))['records']
assert len(primary)==619
from collections import Counter
counts=Counter()
for p in primary:
    rrp=Decimal(str(p['recommendedPrice']))
    d=10 if 1000<=rrp<=10000 else 5 if rrp>10000 else 0
    assert d==p['discountPercent'] and Decimal(str(p['reviewPrice']))==(rrp*(100-d)/100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    assert 'incl. VAT' in p['priceDisplay']
    counts[d]+=1
assert counts=={0:155,5:42,10:422}
parts_bytes=read('assets/new-parts-review.json')
assert hashlib.sha256(parts_bytes).hexdigest()==marker['new_parts']['catalogue_sha256']
home=read('index-new.html').decode();products=read('preview-audio-products.html').decode();css=read('assets/gw-premium-shell.css').decode()
assert 'price:p.reviewPrice??null' in home and 'function advertisedPrice(p)' in home
assert "price.textContent=p.priceDisplay" in products
assert 'color:#172b3e!important;font-size:16px!important' in css
print('HOSTED_PRICING_AND_ASC_PASS',dict(counts),marker['new_parts'])
