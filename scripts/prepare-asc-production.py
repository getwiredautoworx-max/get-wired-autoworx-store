"""Owner-approved ASC revision 2: production intake package, no database or host writes."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from urllib.request import Request,urlopen
import hashlib,json,re,sys,uuid,zipfile
from PIL import Image
import io

BASE='https://238897a5.get-wired-autoworx-store.pages.dev'
EXPECTED_SHA='1b74717c443686ae41caf32fd112f291f4e2ce412f86160d8cabd646a0ef9fa4'
PRICE='Price On Request due to Limited Stock and Availability'
CATEGORIES={'Car Aerials':'b0b4c7d1-2f68-4c8a-9e51-6d2a3f7b8c90','Automotive Globes':'89595653-97d4-4b18-ba69-117547d32ed0','Fuel Pumps':'aa530930-84c5-5a84-b1bb-1e2896d67f3b'}
EXPECTED={'Car Aerials':77,'Automotive Globes':155,'Fuel Pumps':122}
def get(url,max_size=2_000_000):
    with urlopen(Request(url,headers={'User-Agent':'GetWired-approved-production-intake/1.0'}),timeout=40) as response:
        b=response.read(max_size+1)
        assert 0<len(b)<=max_size
        return b
def digest(data):return hashlib.sha256(data).hexdigest()
marker=json.loads(get(BASE+'/qa-build-result.json'))
assert marker['commit']=='439be156bc9b27d61a231a0bea09699a550d6717'
assert marker['new_parts']['catalogue_sha256']==EXPECTED_SHA
data=get(BASE+'/assets/new-parts-review.json')
assert digest(data)==EXPECTED_SHA
rows=json.loads(data)['records']
assert len(rows)==354 and Counter(p['category'] for p in rows)==EXPECTED
assert len({p['publicSku'] for p in rows})==354
dest=Path('assets/products_webp')
dest.mkdir(parents=True,exist_ok=True)
manifest_dir=Path('releases/asc-revision2')
manifest_dir.mkdir(parents=True,exist_ok=True)
def item(p):
    ref=p['publicSku']
    assert re.fullmatch(r'GW(?:CA|AG|FP)-[0-9]{3}',ref)
    assert p['priceDisplay']==PRICE and p['availabilityDisplay']=='Availability to confirm'
    assert p['imageUrl']==f'assets/new-parts/{ref}.webp'
    assert p['title'] and p['description']
    public_sku='GW-'+hashlib.sha256(('GWA-ASC-REV2:'+ref).encode()).hexdigest()[:8].upper()
    image=get(BASE+'/'+p['imageUrl'])
    with Image.open(io.BytesIO(image)) as im:
        assert im.size==(800,800) and im.format=='WEBP'
        assert im.convert('RGBA').getchannel('A').getextrema()==(0,255)
        im.verify()
    path=dest/(public_sku+'.webp')
    if path.exists():assert path.read_bytes()==image, 'Existing image collision'
    path.write_bytes(image)
    spec=dict(p['specifications'])
    spec.update({'Brand':p['brand'] or 'Not specified','Type':p['subcategory'],'Catalogue reference':ref,'price_status':'QUOTE_REQUIRED','price_display':PRICE,'Warranty':'Product Specific Warranty'})
    fit=[str(v) for v in p['fitment'].values() if v]
    return {'catalogue_ref':ref,'public_sku':public_sku,'category_id':CATEGORIES[p['category']],'category':p['category'],'name':p['title'],'description':p['description'],'specifications':spec,'compatible_vehicles':fit,'image_path':path.as_posix(),'image_sha256':digest(image)}
with ThreadPoolExecutor(max_workers=12) as pool: records=list(pool.map(item,rows))
assert len({p['public_sku'] for p in records})==len({p['image_sha256'] for p in records})==354
assert len({p['catalogue_ref'] for p in records})==354
manifest={'approval':'2026-12-10 ASC revision 2 owner-approved, quote-only','source_preview_sha256':EXPECTED_SHA,'withheld':11,'counts':EXPECTED,'records':records}
(manifest_dir/'public-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print('ASC_PRODUCTION_MANIFEST_READY',len(records),digest((manifest_dir/'public-manifest.json').read_bytes()))
# Do not conflate an HTTP 200 parking/placeholder page with a working customer storefront.
for host in ('https://getwiredauto.co.za','https://www.getwiredauto.co.za'):
    try:
        body=get(host+'/',500_000)
        print('PRODUCTION_DOMAIN_READ_ONLY',host,'store_brand_present',b'get wired autoworx' in body.lower(),'bytes',len(body))
    except Exception as e:
        print('PRODUCTION_DOMAIN_READ_ONLY_FAILED',host,type(e).__name__)
