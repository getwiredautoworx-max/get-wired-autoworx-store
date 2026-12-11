import hashlib,html,io,json,os,re,zipfile
from pathlib import Path
from urllib.parse import urlencode
from decimal import Decimal
base=Path('baseline');root=Path('stocked-preview')
m=json.loads((base/'release-manifest.json').read_text())
assert m['commit']=='742920a27af0ef8ca461072d46fb53bb497cc54a' and m['products']==3726
sha=lambda b:hashlib.sha256(b).hexdigest()
raw=(base/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes();assert sha(raw)==m['zip_sha256']
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 for n,d in m['files'].items():
  b=z.read(n);assert sha(b)==d,n
  if n=='.htaccess':continue
  p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
p=root/'index-new.html';s=p.read_text()
audio=json.loads((root/'assets/audio-catalogue-primary-preview.json').read_text())['records']
parts=json.loads((root/'assets/new-parts-review.json').read_text())['records']
assert len(audio)==619 and len(parts)==3107
def once(old,new):
 global s
 assert s.count(old)==1,(old[:140],s.count(old))
 s=s.replace(old,new,1)
# Category routes and original logo remain untouched; only homepage presentation changes.
once('<body class="brightTheme">','<body class="brightTheme gwHome"><script>if(new URLSearchParams(location.search).has("category")){document.body.classList.remove("gwHome");document.body.classList.add("gwBrowse")}</script>')
once('src="https://sbrprosound.co.za/wp-content/uploads/2025/05/43C104-4.jpg" alt="Car Audio &amp; Video"','src="assets/kicker-46cxa4001.jpg" alt="Car Audio &amp; Video"')
# Keep labels concise. No redundant calls to action on every tile.
s,n=re.subn(r'<small>(\d+) products · Browse (?:brands and product types|subcategories)</small><i>OPEN CATEGORY →</i>',r'<small>\1 products</small><i aria-hidden="true">›</i>',s)
assert n==11,n
once('<div class="sectionTitle"><h2>SHOP BY CATEGORY</h2><a id="allProductsLink">VIEW ALL →</a><button class="requestPartQuick" type="button" onclick="window.openPartRequest()">CAN’T FIND A PART? REQUEST IT</button></div>', '<div class="gwIntro"><div><span class="gwEyebrow">GET WIRED AUTOWORX · EST. 2012</span><h1>Find the right part.</h1><p>Auto electrical, sound, spares and accessories.</p></div><div class="gwTrust"><strong>4.7★</strong><span>Google rating</span><span>Nationwide delivery</span></div></div><div class="sectionTitle"><h2>Shop by category</h2><a id="allProductsLink" hidden>View all</a><span class="gwCount">11 departments</span></div>')
once('<div class="sectionTitle"><h2>FEATURED SPECIALS</h2><span class="searchStatus">A small selection of highlights</span><a id="shopAllLink">VIEW ALL PRODUCTS →</a></div>', '<div class="sectionTitle"><div><span class="gwEyebrow gwRed">SELECTED CATALOGUE SAVINGS</span><h2>Specials</h2></div><a id="shopAllLink" hidden>View all</a><span class="gwCount">Prices incl. VAT</span></div>')
# Explicit small selection from verified existing discounted catalogue, not invented promotions.
pick=[('Kicker','46CXA4001'),('JVC','KD-X182BT'),('Focal','KIT ACX165'),('Hertz','78040163')]
rows=[]
for brand,model in pick:
 a=[r for r in audio if r['brand']==brand and r['modelNumber']==model];assert len(a)==1,(brand,model)
 r=a[0];assert r['discountPercent']>0 and Decimal(str(r['reviewPrice']))<Decimal(str(r['recommendedPrice']))
 rows.append(r)
esc=lambda v:html.escape(str(v),quote=True)
money=lambda v:'R'+format(Decimal(str(v)),',.2f')
cards=[]
for r in rows:
 title=r['title'];brand=r['brand'];model=r['modelNumber'];price=Decimal(str(r['reviewPrice']));rrp=Decimal(str(r['recommendedPrice']))
 href='preview-audio-products.html?'+urlencode({'department':'Car Audio','brand':brand,'component':r['component']})
 cards.append(f'<a class="gwSpecial" href="{esc(href)}" data-special-brand="{esc(brand)}" data-special-model="{esc(model)}"><div class="gwSpecialMedia"><span class="gwSaving">SAVE {esc(money(rrp-price))}</span><img src="{esc(r["imageUrl"])}" alt="{esc(title)}" loading="lazy"></div><div class="gwSpecialBody"><span class="gwSpecialBrand">{esc(brand)} · {esc(model)}</span><h3>{esc(title)}</h3><div class="gwSpecialPrice"><strong>{esc(money(price))}</strong><s>{esc(money(rrp))}</s></div><span class="gwAvailability">Price &amp; availability to confirm</span><span class="gwSpecialAction">View product <span aria-hidden="true">›</span></span></div></a>')
once('<div class="products" id="featuredGrid"><div class="searchStatus">Loading specials…</div></div>','<div id="featuredGrid" class="gwSpecialGrid">'+''.join(cards)+'</div><p class="gwSpecialNote">Savings compared with catalogue recommended prices. Current price and supplier availability will be confirmed before ordering.</p>')
once("}renderCats();if(isOwnerPreview){document.getElementById('featured').style.display='none';document.querySelector('#shop .sectionTitle h2').textContent='CATALOGUE PREVIEW';document.getElementById('shop').classList.add('visible');const requestedCategory=new URLSearchParams(location.search).get('category');","}renderCats();if(isOwnerPreview){const requestedCategory=new URLSearchParams(location.search).get('category');")
once("const list=selected?products.filter(p=>ids(selected.id).includes(p.category_id)):products;\n if(selected){document.querySelector('#shop .sectionTitle h2').textContent=selected.name.toUpperCase();document.title=selected.name+' | Get Wired AutoWorx';}\n applyShopControls(list,false);document.getElementById('shopResultCount').textContent=list.length+' products';if(selected)document.getElementById('shop').scrollIntoView();}else render('featuredGrid',products.filter(p=>p.featured).slice(0,4));if(!products.length)document.getElementById('featuredGrid').innerHTML='<div class=\"searchStatus\">Specials are temporarily unavailable. Please try again shortly.</div>';","if(selected){document.body.classList.remove('gwHome');document.body.classList.add('gwBrowse');document.getElementById('shop').classList.add('visible');const list=products.filter(p=>ids(selected.id).includes(p.category_id));document.querySelector('#shop .sectionTitle h2').textContent=selected.name.toUpperCase();document.title=selected.name+' | Get Wired AutoWorx';applyShopControls(list,false);document.getElementById('shopResultCount').textContent=list.length+' products';document.getElementById('shop').scrollIntoView();}else{document.getElementById('shop').classList.remove('visible');document.getElementById('allProductsGrid').replaceChildren();}}")
once("function show(list){document.getElementById('shop').classList.add('visible');","function show(list){document.body.classList.remove('gwHome');document.body.classList.add('gwBrowse');document.getElementById('shop').classList.add('visible');")
once("if(!q){document.getElementById('shop').classList.remove('visible');render('featuredGrid',products.filter(p=>p.featured).slice(0,4));return}","if(!q){document.getElementById('shop').classList.remove('visible');document.getElementById('allProductsGrid').replaceChildren();if(!new URLSearchParams(location.search).has('category')){document.body.classList.remove('gwBrowse');document.body.classList.add('gwHome')}return}")
once("if(attempt===2){document.getElementById('shop').classList.add('visible');document.getElementById('shopResultCount').textContent='Product listings could not load. Refresh to retry; all category links remain available.';return}","if(attempt===2){if(new URLSearchParams(location.search).has('category')){document.getElementById('shop').classList.add('visible');document.getElementById('shopResultCount').textContent='Product listings could not load. Refresh to retry; all category links remain available.'}return}")
# Normal navigation: explicit home route, category anchor and part-search modal.
s=s.replace('href="#home"','href="index-new.html?ownerPreview=1"').replace('href="#categories"','href="index-new.html?ownerPreview=1#categories"').replace('href="#catalogueSearch"','href="#part-search" onclick="event.preventDefault();window.openPartSearch()"')
once('<a href="#services">SERVICES</a>','<a href="index-new.html?ownerPreview=1#featured">SPECIALS</a>')
# Preserve original part request modal and footer. Move user-requested service details into footer text, not a homepage content section.
once('Nationwide delivery available</div><div><b>Google Rating','Nationwide delivery available<br>Installation services available</div><div><b>Google Rating')
script="""<script id="gw-home-specials">document.addEventListener('click',e=>{const a=e.target.closest('[data-special-model]');if(!a)return;const match=(window.gwProducts||[]).find(p=>p.brand===a.dataset.specialBrand&&p.specifications?.Model===a.dataset.specialModel);if(match&&typeof window.gwOpenProduct==='function'){e.preventDefault();window.gwOpenProduct(match)}});</script>"""
once('</head>','<link rel="stylesheet" href="assets/gw-home-premium.css"></head>')
once('</body>',script+'</body>')
p.write_text(s)
q=root/'owner-preview.html';s=q.read_text();s,n=re.subn(r'previewBuild=[^"&]+','previewBuild=3726-premium-home-v2',s,count=1);assert n==1;q.write_text(s)
q=root/'qa-build-result.json';d=json.loads(q.read_text());d.update(commit=os.environ['GITHUB_SHA'],home_design={'roots':11,'specials':len(rows),'normal_home_products':0,'baseline':m['commit']});q.write_text(json.dumps(d))
(root/'assets/gw-home-premium.css').write_text(Path('gw-home-premium.css').read_text())
for n,d in m['files'].items():
 if n not in ['.htaccess','index-new.html','owner-preview.html','qa-build-result.json']:assert sha((root/n).read_bytes())==d,n
print('HOME_DESIGN_ASSEMBLY_PASS',len(rows),3726,flush=True)
