"""Customer-only package checks: no supplier data, validated price rules, image integrity."""
import json,hashlib,re
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path,PurePosixPath
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
root=Path('stocked-preview')
def read(n):return json.loads((root/n).read_text())
parts=read('assets/new-parts-review.json')['records'];audio=read('assets/audio-catalogue-primary-preview.json')['records']
marker=read('qa-build-result.json');assert len(audio)==619 and len(parts)==marker['new_parts']['review_records']
assert len({p['publicSku'] for p in parts})==len(parts)
assert all(p['priceDisplay']=='Price On Request due to Limited Stock and Availability' and p['availabilityDisplay']=='Availability to confirm' for p in parts)
forbidden={'suppliersku','suppliercode','suppliername','supplierid','dealercost','costprice','internalsku','stockSnapshot'.lower(),'sourcefilename','suppliercost','purchaseprice'}
def scan(value):
    if isinstance(value,dict):
        for key,child in value.items():
            assert re.sub('[^a-z0-9]','',key.lower()) not in forbidden,('confidential field',key)
            scan(child)
    elif isinstance(value,list):
        for child in value:scan(child)
scan(parts);scan(audio)
dcounts=Counter()
for p in audio:
    r=Decimal(str(p['recommendedPrice']));actual=Decimal(str(p['reviewPrice']))
    # Reproduce the previously verified release policy, not an unapproved price change.
    percent=10 if Decimal(1000)<=r<=Decimal(10000) else 5 if r>Decimal(10000) else 0
    assert r>0 and int(p['discountPercent'])==percent
    assert actual==(r*(100-percent)/100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    assert 'incl. VAT' in p['priceDisplay'] and p['availabilityDisplay']=='Availability to confirm'
    dcounts[percent]+=1
def local(n):
    p=PurePosixPath(n)
    assert not p.is_absolute() and '..' not in p.parts and '\\' not in n
    return root/n
def check(row):
    n=row['imageUrl'];p=local(n);assert p.is_file(),n
    with Image.open(p) as im:assert im.size==(800,800),n;im.verify()
    with Image.open(p) as im:im.load()
with ThreadPoolExecutor(max_workers=8) as pool:list(pool.map(check,parts))
audio_local={p['imageUrl'] for p in audio if p.get('imageUrl','').startswith('assets/')}
for name in audio_local:
    with Image.open(local(name)) as im:im.verify()
# Report any remote/blank audio images without implying they are verified by local byte checks.
audio_other=sum(not p.get('imageUrl','').startswith('assets/') for p in audio)
assert all((root/f).is_file() for f in ['terms-and-conditions.html','returns-refunds.html','privacy-policy.html','quote-review-demo.html'])
report={'asc_images_decoded':len(parts),'audio_local_unique_images':len(audio_local),'audio_other_image_records':audio_other,'audio_prices_checked':len(audio),'audio_discount_counts':dict(dcounts),'private_fields_found':0,'total':len(parts)+len(audio)}
Path('release-quality-audit.json').write_text(json.dumps(report,indent=2))
print('RELEASE_QUALITY_PASS',json.dumps(report),flush=True)
