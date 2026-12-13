"""Build a non-transactional catalogue expansion from audited, hash-pinned supplier ZIPs."""
import hashlib, io, json, os, re, sys, uuid, zipfile
from pathlib import Path
from collections import Counter
from decimal import Decimal
from PIL import Image,ImageDraw
from bs4 import BeautifulSoup
S=json.loads(Path('dec12-intake-pins.json').read_text())
H=lambda b:hashlib.sha256(b).hexdigest()
gitsha=lambda b:hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()
norm=lambda s:re.sub('[^A-Z0-9]','',str(s or '').upper())
dump=lambda d:json.dumps(d,ensure_ascii=False,separators=(',',':'))
root=Path('stocked-preview'); mf=next(Path('baseline').rglob('release-manifest.json')); m=json.loads(mf.read_text())
assert m['commit']==S['baseline_commit'] and m['products']==3726 and m['asc']==3107 and m['audio']==619
raw=(mf.parent/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes();assert H(raw)==m['zip_sha256']
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 assert set(z.namelist())==set(m['files'])
 for n,d in m['files'].items():
  assert not Path(n).is_absolute() and '..' not in Path(n).parts
  b=z.read(n);assert H(b)==d,n
  if n=='.htaccess':continue
  p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
assets=root/'assets'; pp=assets/'new-parts-review.json'; data=json.loads(pp.read_text());parts=data['records']; audio=json.loads((assets/'audio-catalogue-primary-preview.json').read_text())['records']
oldparts=list(parts);assert len(parts)==3107 and len(audio)==619
assert sum(p.get('promotion')=='Festive Opening Deals' for p in parts)==249
qp=assets/'gw-quotation-catalogue.json'; quotes=json.loads(qp.read_text());oldquotes=list(quotes);assert len(quotes)==3726
entry=assets/'quotation-entry.js'; oldentry=entry.read_text()
match=re.search(r'const map=(\{.*?\});const known=',oldentry);assert match
mapping=json.loads(match.group(1));assert len(mapping)==len(set(mapping.values()))==3726
assert {q['public_sku'] for q in quotes}==set(mapping.values())
tree=assets/'category-tree.json';tax=json.loads(tree.read_text());cats=tax['categories'];byid={c['id']:c for c in cats}
assert len(byid)==len(cats)
oldcats={c['id']:dict(c) for c in cats}
ns=uuid.UUID('e6408741-24ed-48c7-8843-1345dce41956')
def ancestor(c,rootid):
 seen=set()
 while c:
  assert c['id'] not in seen
  seen.add(c['id'])
  if c['id']==rootid:return True
  c=byid.get(c.get('parent_id'))
 return False
def newcat(name,parent):
 ident=str(uuid.uuid5(ns,'dec12-category:'+str(parent)+':'+name.casefold()))
 slug=re.sub('[^a-z0-9]+','-',name.lower()).strip('-')
 if any(c.get('slug')==slug for c in cats):slug+='-'+ident[:8]
 c={'id':ident,'name':name,'slug':slug,'parent_id':parent,'active':True,'sort_order':90,'direct_active_products':0}
 assert ident not in byid
 cats.append(c);byid[ident]=c
 return c
roots={c['name']:c for c in cats if c.get('parent_id') is None and c.get('active') is not False}
created_roots=[]
for name in ['Camping & Outdoors','4x4 & Recovery']:
 if name not in roots:
  roots[name]=newcat(name,None);created_roots.append(roots[name])
assert len(created_roots)==2
aliases={
 ('Camping & Outdoors','Torches & Lighting'):'Camping Lighting & Torches',
 ('Camping & Outdoors','Lamps & Torches'):'Camping Lighting & Torches',
 ('Camping & Outdoors','Camp Lights & Lanterns'):'Camping Lighting & Torches',
 ('Camping & Outdoors','Cooler Bags'):'Picnic & Cooler Bags',
 ('Camping & Outdoors','Braai Essentials'):'Braai & BBQ',
 ('Camping & Outdoors','Camping Equipment & Pumps'):'Camping Equipment',
 ('Trailer & Towing','Cargo Nets & Tie Downs'):'Tie Downs & Cargo Nets',
 ('4x4 & Recovery','High Lift Jacks & Accessories'):'Jacks & Recovery Accessories'
}
def category(main,sub,title):
 assert main in roots,main
 rootcat=roots[main];sub=aliases.get((main,sub),sub)
 matches=[c for c in cats if c['name'].casefold()==sub.casefold() and c.get('active') is not False and c['id']!=rootcat['id'] and ancestor(c,rootcat['id'])]
 assert len(matches)<=1,(main,sub,matches)
 c=matches[0] if matches else newcat(sub,rootcat['id'])
 if sub=='Wheel Covers':
  size=re.search(r'\b(1[3-7])\s*(?:"|”|inch|inches|in\b)',title,re.I)
  if size:
   leaf=[d for d in cats if d.get('parent_id')==c['id'] and d['name'].startswith(size.group(1)+'"')]
   if len(leaf)==1:c=leaf[0]
 # If an existing department has children, use a real child for new unclassified records,
 # rather than replacing its established browse route.
 if any(d.get('parent_id')==c['id'] for d in cats) and not c.get('nativeParts'):
  name='Additional '+sub
  children=[d for d in cats if d.get('parent_id')==c['id'] and d['name']==name]
  c=children[0] if children else newcat(name,c['id'])
 return c
sys.path.insert(0,str(Path('intake-source/scripts').resolve()))
from supplier_intake_gate import audit,workbook
seen_refs=set(mapping);seen_codes=set();seen_public=set(mapping.values());new=[];held=[];count=0
review=[]
for pin in S['pins']:
 f=Path('intake-source')/pin['path'];b=f.read_bytes()
 assert len(b)==pin['bytes'] and gitsha(b)==pin['sha'],pin['path']
 result=audit(f);assert result['status']=='STRUCTURAL_PASS_VISUAL_REVIEW_REQUIRED' and not result['errors'],result
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  book=next(n for n in z.namelist() if n.lower().endswith('.xlsx'))
  _,rows=workbook(z.read(book))['Approved Products'];count+=len(rows)
  for r in rows:
   ref=r['get wired sku'].strip()
   if ref in S['holds']:
    held.append(ref);continue
   source_ref=ref
   # Rigging source prefix was already used by earlier regulator products.
   # Preserve prior identities; assign one new namespace to all 49 rigging rows.
   if pin['path'].endswith('ASC_Rigging_Final_Import_Part1.zip'):
    assert ref.startswith('GWRG-');ref='GWRIG26-'+ref.split('-',1)[1]
   code=norm(r['supplier sku']);assert code and code not in seen_codes,(ref,code)
   assert ref not in seen_refs,ref
   seen_codes.add(code);seen_refs.add(ref)
   sku='GW-'+H(('GWA-ASC:'+ref).encode())[:8].upper();assert sku not in seen_public
   seen_public.add(sku);mapping[ref]=sku
   title=r['product name'];desc=r['product description'];main=r['main category'];sub=r['subcategory']
   c=category(main,sub,title)
   name=r['image filename'].replace('\\','/').split('/')[-1]
   matches=[n for n in z.namelist() if n.endswith('.png') and n.split('/')[-1]==name];assert len(matches)==1,ref
   rel='assets/dec12-parts/'+ref+'.png';dest=root/rel;dest.parent.mkdir(parents=True,exist_ok=True)
   im=z.read(matches[0]);dest.write_bytes(im)
   c['direct_active_products']=int(c.get('direct_active_products',0))+1;c['nativeParts']=True
   c.setdefault('imageUrl',rel)
   k=c
   while k.get('parent_id'):
    k=byid[k['parent_id']];k.setdefault('imageUrl',rel)
   brand=r.get('brand','')
   if not brand or re.search(r'not specified|not stated|unknown|accessories spares centre|^asc$',brand,re.I):brand=''
   price=None;display='Price On Request'
   if r.get('selling price (zar)',''):
    assert 'October_1003' in pin['path'],ref
    price=int(Decimal(r['selling price (zar)'])*100);assert price>0
    display=f'R{price/100:,.2f} incl. VAT · indicative'
   p={'publicSku':ref,'category':main,'subcategory':c['name'],'categoryId':c['id'],'title':title,'description':desc,'brand':brand,'specifications':{'Application':r['product application']},'fitment':{},'imageUrl':rel,'priceDisplay':display,'availabilityDisplay':'Price and stock availability to confirm','warranty':'Product specific warranty'}
   if r.get('catalogue fitment'):p['fitment']={'Catalogue application':r['catalogue fitment']}
   parts.append(p);new.append(p);quotes.append({'public_sku':sku,'reference':ref,'name':title,'display_price':price})
   review.append({'reference':ref,'source_reference':source_ref,'canonical_sku':sku,'category_id':c['id'],'main':main,'image':rel,'image_sha256':H(im),'display_price':price})
assert count==S['expected_source_rows']==1411 and len(held)==len(set(held))==9 and set(held)==set(S['holds'])
assert sum(x['reference']!=x['source_reference'] for x in review)==49
assert len(new)==S['expected_additions']==1402 and len(parts)==4509 and len(quotes)==len(mapping)==5128
assert parts[:3107]==oldparts and quotes[:3726]==oldquotes
assert len({p['publicSku'] for p in parts})==4509 and len({q['public_sku'] for q in quotes})==5128
assert sum(x['display_price'] is not None for x in review)==7
assert all((root/p['imageUrl']).is_file() for p in parts)
# Source-derived department art only for the two new departments. Existing artwork unchanged.
byref={p['publicSku']:p for p in new}
def department_art(c,refs):
 canvas=Image.new('RGBA',(660,330),(5,17,34,255));d=ImageDraw.Draw(canvas)
 for i in range(-330,900,18):d.line((i,330,i+330,0),fill=(13,39,72,255),width=2)
 d.polygon([(0,330),(250,0),(365,0),(115,330)],fill=(10,74,136,255))
 for i,ref in enumerate(refs):
  im=Image.open(root/byref[ref]['imageUrl']).convert('RGBA');im=im.crop(im.getbbox());im.thumbnail((296,278),Image.Resampling.LANCZOS)
  canvas.alpha_composite(im,(i*330+(330-im.width)//2,(330-im.height)//2))
 rel='assets/gw-shell/dec12-'+c['slug']+'.webp';canvas.convert('RGB').save(root/rel,quality=90,method=6);c['imageUrl']=rel
department_art(roots['4x4 & Recovery'],['GW4X-065','GW4X-363'])
department_art(roots['Camping & Outdoors'],['GW4X-139','GW4X-157'])
for c in cats:
 if c['id'] in oldcats:
  old=oldcats[c['id']]
  for key in ('name','parent_id','slug'):
   assert c.get(key)==old.get(key)
  if old.get('imageUrl'):assert c['imageUrl']==old['imageUrl']
# Remove the supplier suffix from the two verified water bags in both customer views.
for ref,colour in [('GWMT-079','Blue'),('GWMT-080','Orange')]:
 i,= [i for i,row in enumerate(parts) if row['publicSku']==ref]
 j,= [j for j,row in enumerate(quotes) if row['public_sku']==mapping[ref]]
 label=f'Waterproof Bag 10L {colour}'
 for value in (parts[i]['title'],parts[i]['description'],quotes[j]['name']):
  assert ' '.join(value.casefold().split()) in (label.casefold(),label.casefold()+' asc marine'),ref
 parts[i]=dict(parts[i],title=label,description=f'{colour} waterproof bag with a 10L capacity.')
 quotes[j]=dict(quotes[j],name=label)
pp.write_text(dump(data));qp.write_text(dump(quotes));tree.write_text(dump(tax))
entry.write_text(oldentry[:match.start(1)]+dump(mapping)+oldentry[match.end(1):])
# Bind quotation UI's exact catalogue completeness guard to the new release.
ui=assets/'quotation-ui.js'; u=ui.read_text()
assert u.count('known.size!==3726')==1
u=u.replace('known.size!==3726','known.size!==5128 || catalogue.length!==5128')
ui.write_text(u)

# Replace only the embedded snapshot and the exact completeness count. Keep the hero and all existing art.
home=root/'index-new.html';h=home.read_text()
a=h.index('let products=[],categories=')+len('let products=[],categories=');b=h.index(',cart=',a)
assert isinstance(json.loads(h[a:b]),list)
h=h[:a]+dump(cats).replace('<','\\u003c')+h[b:]
assert 'data.records.length!==3107' in h
h=h.replace('data.records.length!==3107','data.records.length!==4509')
soup=BeautifulSoup(h,'html.parser');grid=soup.select_one('#categoryGrid');assert grid and len(grid.select('.rootCategoryLink'))==11
for c in created_roots:
 tile=BeautifulSoup('<div class="catWrap rootCategoryLink"><a class="catBtn catalogueLink"><span class="catArt"><img loading="lazy"></span><span class="catContent"><b></b><i>›</i></span></a></div>','html.parser').div
 tile.a['href']='preview-category.html?id='+c['id'];tile.img['src']=c['imageUrl'];tile.img['alt']=c['name']+' department illustration';tile.b.string=c['name'].upper();grid.append(tile)
assert len(grid.select('.rootCategoryLink'))==13
style=soup.new_tag('style',id='gw-readable-product-cards')
style.string="""html body article.product[data-id]{background:#fff!important;color:#162f46!important}
html body article.product[data-id] :is(p,small,.productBrand,.productFitment,.productSku){color:#354c60!important;opacity:1!important;font:500 14px/1.45 Arial,sans-serif!important;overflow-wrap:anywhere}
html body article.product[data-id] :is(p.productDescription,[data-product-description]){color:#1b344a!important;font:400 15px/1.48 Arial,sans-serif!important;white-space:normal!important;max-height:none!important;height:auto!important;display:block!important;overflow:visible!important;margin:6px 0 9px!important}
html body article.product[data-id] h3{color:#102b41!important;font-size:16px!important;line-height:1.3!important}
html body article.product[data-id] .stockBadge.confirm{color:#874400!important;background:#fff3d6!important;font-size:13px!important}
html body article.product[data-id] .prodImg{background:#fff!important;display:flex!important;align-items:center!important;justify-content:center!important;box-sizing:border-box!important;padding:6px!important}
html body article.product[data-id] .prodImg img{width:100%!important;height:100%!important;min-height:0!important;min-width:0!important;object-fit:contain!important;object-position:center!important;transform:none!important}
@media(max-width:600px){html body article.product[data-id] :is(p.productDescription,[data-product-description]){font-size:14px!important}html body article.product[data-id] .prodImg{height:145px!important}}"""
soup.head.append(style)
home.write_text(str(soup))
# Existing unified nav is reused on every content page. No separate shop or route.
for f in root.glob('*.html'):
 s=f.read_text()
 if 'class="gwUnifiedNav"' not in s:continue
 p=BeautifulSoup(s,'html.parser');nav=p.select_one('.gwUnifiedNav');assert nav
 for c in created_roots:
  a=p.new_tag('a',href='preview-category.html?id='+c['id']);a.string=c['name'];nav.append(a)
 f.write_text(str(p))
catpage=root/'preview-category.html';s=catpage.read_text()
s,n=re.subn(r'const ROOTS\s*=\s*\[.*?\];','const ROOTS='+dump([[c['name'],c['id']] for c in roots.values()])+';',s,count=1,flags=re.S);assert n==1
catpage.write_text(s)
basket=root/'quotation-basket.html';s=basket.read_text();basket.write_text(s.replace('Search 3,726 reviewed products','Search 5,128 reviewed products'))
p=root/'qa-build-result.json';marker=json.loads(p.read_text())
marker['commit']=os.environ['GITHUB_SHA'];marker['new_parts'].update(review_records=4509,total_native_products=5128,catalogue_sha256=H(pp.read_bytes()))
marker['quote_review']['canonical_products']=5128
for k in ('reference_shell','category_recovery'):
 if k in marker:
  marker[k]['products']=5128
  if 'root_categories' in marker[k]:marker[k]['root_categories']=13
  if 'roots' in marker[k]:marker[k]['roots']=13
marker['dec12_expansion']={'source':S['source_commit'],'archives':39,'source_rows':1411,'added':1402,'held':9,'total':5128,'preview_only':True,'no_live_writes':True,'audio_preserved':619,'festive_preserved':249}
p.write_text(dump(marker))
# All old product image bytes, source audio, approved hero art, guard and policies remain intact.
assert H((assets/'audio-catalogue-primary-preview.json').read_bytes())==m['files']['assets/audio-catalogue-primary-preview.json']
for n,d in m['files'].items():
 if n.startswith('assets/') and Path(n).suffix.lower() in ('.png','.jpg','.jpeg','.webp','.svg','.gif'):assert H((root/n).read_bytes())==d,n
assert H((root/'owner-preview.html').read_bytes())==m['files']['owner-preview.html']
Path('dec12-build-review.json').write_text(json.dumps({'count':len(new),'total':len(quotes),'records':review,'held':held,'root_ids':{c['name']:c['id'] for c in created_roots}},indent=2))
print('DEC12_EXPANSION_BUILD_PASS 39 ZIP 1402 ADDITIONS 9 HOLD 5128 TOTAL 249 FESTIVE 619 AUDIO',flush=True)
