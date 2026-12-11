import json,hashlib,os,re
from pathlib import Path
from urllib.parse import urlparse
src=Path('catalogue-evidence/inactive-review-manifest.json')
raw=src.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='168bf9229175370ac33d601170058fba2a79fa98a84c079723b6d90aa722a340'
m=json.loads(raw)
assert len(m['products'])==3726 and len(m['categories'])==325
assert m['activation_authorized'] is False and m['existing_identity_digest']=='967e93c926fe5601d3044dd16d9c2bd9'
out=Path('reviewed-catalogue-transfer');out.mkdir(exist_ok=True)
categories=[{k:c[k] for k in ['id','name','slug','parent_id']} for c in m['categories']]
assert len({c['id'] for c in categories})==len({c['slug'] for c in categories})==325
catids={c['id'] for c in categories}
assert all(c['parent_id'] is None or c['parent_id'] in catids for c in categories)
def write(name,obj):
 b=json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()
 (out/name).write_bytes(b)
 return {'name':name,'sha256':hashlib.sha256(b).hexdigest(),'md5':hashlib.md5(b).hexdigest(),'count':len(obj)}
def clean_specs(p):
 s=p['specifications']
 if isinstance(s,dict):
  assert all(not re.search(r'cost|supplier|purchase',k,re.I) for k in s)
 elif isinstance(s,list):
  labels={'Features mentioned in supplier title':'Listed features','Supplier correction':'Model identification correction'}
  assert all(isinstance(k,dict) and set(k)<= {'label','value'} for k in s)
  s=[{'label':labels.get(k['label'],k['label']),'value':k['value']} for k in s]
  assert all(not re.search(r'cost|supplier|purchase',k['label'],re.I) for k in s)
 else: raise ValueError('Unexpected specifications shape')
 return s
products=[]
for p in m['products']:
 assert p['active'] is False and p['stock_quantity']==p['price']==0 and p['price_status']=='QUOTE_REQUIRED'
 assert re.fullmatch('GW-[A-F0-9]{8}',p['public_sku']) and p['category_id'] in catids
 assert p['name'].strip() and p['description'].strip()
 img=p['image_path']
 # Only existing publicly displayed relative asset locations are transferred.
 # External supplier/retailer URLs remain in the verified original preview rather
 # than being copied into a new public bridge; they will be reconciled separately.
 if not img.startswith('assets/'): img=None
 products.append(dict(public_sku=p['public_sku'],preview_reference=p['preview_reference'],category_id=p['category_id'],name=p['name'],description=p['description'],image_path=img,specifications=clean_specs(p),fitment=p['fitment'],brand=p['brand'],display_price=p['display_price'],legacy_identity=p['legacy_identity']))
assert len({p['public_sku'] for p in products})==len({p['preview_reference'] for p in products})==3726
assert sum(p['legacy_identity'] for p in products)==354
parts=[write('categories.json',categories)]
for i in range(0,len(products),200):parts.append(write(f'products-{i//200:02d}.json',products[i:i+200]))
write('identity-map.json',{p['preview_reference']:p['public_sku'] for p in products})
(out/'index.json').write_text(json.dumps(dict(source_sha256=hashlib.sha256(raw).hexdigest(),products=3726,categories=325,legacy=354,new=3372,parts=parts,all_inactive=True,external_image_links_omitted=sum(p['image_path'] is None for p in products)),indent=2))
print('SANITIZED_INACTIVE_CATALOGUE_TRANSFER_PASS',len(products),len(categories),len(parts),flush=True)
