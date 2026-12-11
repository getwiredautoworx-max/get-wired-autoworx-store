"""Prepare inactive-only, repeatable database reconciliation from the exact released package.
Never connects to Supabase, publishes data or claims stock confirmation."""
import hashlib,io,json,re,sqlite3,uuid,zipfile
from collections import Counter
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path
base=Path('baseline');m=json.loads((base/'release-manifest.json').read_text())
assert m['commit']=='742920a27af0ef8ca461072d46fb53bb497cc54a' and m['products']==3726
raw=(base/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes()
sha=lambda x:hashlib.sha256(x).hexdigest()
assert sha(raw)==m['zip_sha256']
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 for n in ['assets/category-tree.json','assets/new-parts-review.json','assets/audio-catalogue-primary-preview.json']:
  assert sha(z.read(n))==m['files'][n]
 cats=json.loads(z.read('assets/category-tree.json'))['categories']
 parts=json.loads(z.read('assets/new-parts-review.json'))['records']
 audio=json.loads(z.read('assets/audio-catalogue-primary-preview.json'))['records']
assert len(parts)==3107 and len(audio)==619
ns=uuid.UUID('e6408741-24ed-48c7-8843-1345dce41956')
def catid(x):
 try:return str(uuid.UUID(x))
 except ValueError:return str(uuid.uuid5(ns,'category:'+x))
catids={c['id']:catid(c['id']) for c in cats}
assert len(set(catids.values()))==len(cats)
dups=Counter(c['slug'] for c in cats)
categories=[]
for c in cats:
 slug=c['slug']
 if dups[slug]>1 and c.get('nativeParts'):slug=slug+'-products'
 categories.append(dict(id=catids[c['id']],preview_id=c['id'],name=c['name'],slug=slug,parent_id=catids[c['parent_id']] if c['parent_id'] else None,active=False))
assert len({c['slug'] for c in categories})==len(categories)
# Explicit component mapping; no category inferred from title.
audio_groups={
 'Amplifiers':'1df1ff82-7eff-4d8c-8f8c-0f18f72a56ca',
 'Cameras & Monitors':'b467d7f9-7ef3-4fa2-8e87-41530e1bcabb',
 'Head Units & Media Players':'7dfa871f-ae4d-4be0-87f2-8685d50ae6bb',
 'Signal Processing & Crossovers':'3fb18314-b5c5-4edf-8db2-00a29e18d027',
 'Speakers & Component Kits':'934a47fc-14b2-4d08-a3ea-9c5254076a5a',
 'Car Speakers & Tweeters':'934a47fc-14b2-4d08-a3ea-9c5254076a5a',
 'Subwoofers (Drivers)':'4eebc099-4821-4bb9-82ac-8181192f5e00',
 'Subwoofer Enclosures & Powered Subs':'4eebc099-4821-4bb9-82ac-8181192f5e00',
}
for component in ['Trims','Harnesses','Wiring Kits','Grilles, Mounts & Accessories','Grilles & Merchandise','Accessories','Sound Deadening & Acoustic Treatment','Audio Bundles & Combos']:
 if component=='Accessories':audio_groups[component]='8d3c2e91-8b57-4b2c-9a7d-3f0f6a2b4c11';continue
 ident='audio-component:'+component
 u=catid(ident);slug='audio-'+re.sub('[^a-z0-9]+','-',component.lower()).strip('-')
 categories.append(dict(id=u,preview_id=ident,name=component,slug=slug,parent_id='e3d19d20-fb46-426c-9f64-221d863add0b',active=False))
 audio_groups[component]=u
assert set(audio_groups)=={p['component'] for p in audio}
assert len({c['slug'] for c in categories})==len(categories)
legacy_prefixes={'GWCA','GWAG','GWFP'}
sku=lambda key:'GW-'+sha(key.encode())[:8].upper()
products=[]
for p in parts:
 ref=p['publicSku'];legacy=ref.split('-')[0] in legacy_prefixes
 canonical=sku(('GWA-ASC-REV2:' if legacy else 'GWA-ASC:')+ref)
 assert p['priceDisplay'].startswith('Price On Request')
 products.append(dict(public_sku=canonical,preview_reference=ref,category_id=catids[p['categoryId']],name=p['title'],description=p['description'],image_path=p['imageUrl'],specifications=p['specifications'],fitment=p['fitment'],brand=p['brand'],active=False,stock_quantity=0,price=0,display_price=None,price_status='QUOTE_REQUIRED',legacy_identity=legacy))
for p in audio:
 ref=p['brand']+':'+p['modelNumber'];canonical=sku('GWA-AUDIO:'+ref)
 recommended=Decimal(str(p['recommendedPrice']));discount=0 if recommended<1000 else 10 if recommended<=10000 else 5
 display=(recommended*(100-discount)/100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
 assert discount==p['discountPercent'] and display==Decimal(str(p['reviewPrice'])),ref
 products.append(dict(public_sku=canonical,preview_reference=ref,category_id=audio_groups[p['component']],name=p['title'],description=p['description'],image_path=p['imageUrl'],specifications=p['technicalSpecifications'],fitment={},brand=p['brand'],active=False,stock_quantity=0,price=0,display_price=str(display),recommended_price=str(recommended),discount_percent=discount,price_status='QUOTE_REQUIRED',legacy_identity=False))
assert len(products)==len({p['public_sku'] for p in products})==3726
assert len({p['preview_reference'] for p in products})==3726
legacy=sorted((p['preview_reference'],p['public_sku']) for p in products if p['legacy_identity'])
assert len(legacy)==354
digest=hashlib.md5(','.join(a+':'+b for a,b in legacy).encode()).hexdigest()
assert digest=='967e93c926fe5601d3044dd16d9c2bd9','Existing database identity mismatch'
# Referential integrity and replay test on temporary database, not a live import.
db=sqlite3.connect(':memory:');db.execute('PRAGMA foreign_keys=ON')
db.executescript('CREATE TABLE cats(id TEXT PRIMARY KEY, slug TEXT UNIQUE NOT NULL,parent_id TEXT REFERENCES cats(id) DEFERRABLE INITIALLY DEFERRED); CREATE TABLE products(id INTEGER PRIMARY KEY,sku TEXT UNIQUE NOT NULL,ref TEXT UNIQUE NOT NULL,category_id TEXT NOT NULL REFERENCES cats(id),active INTEGER CHECK(active=0),stock INTEGER CHECK(stock=0));')
with db:
 for c in categories:db.execute('INSERT INTO cats VALUES(?,?,?)',(c['id'],c['slug'],c['parent_id']))
 for ref,sku_ in legacy:db.execute('INSERT INTO products(sku,ref,category_id,active,stock) VALUES(?,?,?,?,?)',(sku_,ref,catids['1a13bc42-4f54-44f6-9658-36d141b77f4b'],0,0))
 before=dict(db.execute('SELECT sku,id FROM products'))
 for _ in range(2):
  for p in products:db.execute('INSERT INTO products(sku,ref,category_id,active,stock) VALUES(?,?,?,?,?) ON CONFLICT(sku) DO UPDATE SET category_id=excluded.category_id WHERE products.ref=excluded.ref',(p['public_sku'],p['preview_reference'],p['category_id'],0,0))
 assert db.execute('SELECT count(*) FROM products').fetchone()[0]==3726
 after=dict(db.execute('SELECT sku,id FROM products'))
 assert all(after[k]==v for k,v in before.items())
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
out=Path('reconciliation-output');out.mkdir(exist_ok=True)
# Mapping only, deliberately no live mutation statement, secrets or costs.
(out/'inactive-review-manifest.json').write_text(json.dumps(dict(source_commit=m['commit'],existing_identity_digest=digest,existing=354,new=3372,categories=categories,products=products,activation_authorized=False,requires=['live schema/price policy review','current supplier availability','owner approval']),ensure_ascii=False))
print('OFFLINE_CATALOGUE_RECONCILIATION_PASS',json.dumps({'products':len(products),'existing_preserved':354,'new':3372,'categories':len(categories),'all_inactive':True,'duplicate_skus':0,'replay_safe':True,'existing_identity_digest':digest}),flush=True)
