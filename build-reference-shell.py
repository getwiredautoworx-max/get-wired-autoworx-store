import hashlib,html,io,json,os,re,zipfile,shutil,urllib.request,time
from pathlib import Path
from bs4 import BeautifulSoup
from PIL import Image,ImageChops,ImageOps,ImageDraw,ImageFilter
root=Path('stocked-preview');base=Path('baseline');manifest=list(base.rglob('release-manifest.json'));assert len(manifest)==1,manifest;base=manifest[0].parent;m=json.loads(manifest[0].read_text())
assert m['commit']=='be8338167de7f3025fc8ae6877d6a0a582f5bbfc' and m['products']==3726
sha=lambda b:hashlib.sha256(b).hexdigest()
raw=(base/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes();assert sha(raw)==m['zip_sha256']
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 for n,d in m['files'].items():
  b=z.read(n);assert sha(b)==d,n
  if n=='.htaccess':continue
  p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
assets=root/'assets';art=assets/'gw-shell';art.mkdir(exist_ok=True)
cats=json.loads((assets/'category-tree.json').read_text())['categories'];parts=json.loads((assets/'new-parts-review.json').read_text())['records'];audio=json.loads((assets/'audio-catalogue-primary-preview.json').read_text())['records'];assert len(parts)==3107 and len(audio)==619
byref={p['publicSku']:p for p in parts};bycat={c['id']:c for c in cats};audioid='1a13bc42-4f54-44f6-9658-36d141b77f4b'
# Decorative artwork, not replacement SKU images. Only use actual released catalogue photographs.
# Remove connected white margins, preserve interior highlights and product features.
def cut(path):
 im=Image.open(root/path).convert('RGBA');im.thumbnail((540,400),Image.Resampling.LANCZOS)
 rgb=im.convert('RGB');mask=Image.new('L',im.size);mask.putdata([255 if min(t)>239 else 0 for t in rgb.getdata()])
 # Flood fill outer background via binary mask; retain internal white metal and labels.
 pad=Image.new('L',(im.width+2,im.height+2),255);pad.paste(mask,(1,1));ImageDraw.floodfill(pad,(0,0),128,thresh=0)
 bg=pad.crop((1,1,im.width+1,im.height+1)).point(lambda x:0 if x==128 else 255)
 im.putalpha(ImageChops.multiply(im.getchannel('A'),bg));bbox=im.getbbox()
 if bbox:im=im.crop(bbox)
 return im
def montage(name,paths):
 w,h=660,330;img=Image.new('RGBA',(w,h),(3,12,29,255));d=ImageDraw.Draw(img)
 for i in range(0,w+h,16):
  d.line((i,-10,i-h,h+10),fill=(12,29,56,255),width=2)
 glow=Image.new('RGBA',img.size);g=ImageDraw.Draw(glow);g.polygon([(0,300),(420,-60),(540,-60),(100,340)],fill=(0,98,255,230));g.polygon([(440,340),(660,110),(660,180),(535,340)],fill=(232,10,35,220));img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(34)))
 d=ImageDraw.Draw(img)
 d.line((0,307,400,-10),fill=(18,135,249,255),width=3);d.line((34,340,464,0),fill=(0,73,179,255),width=2);d.line((450,340,660,123),fill=(233,30,51,255),width=3)
 for i,path in enumerate(paths):
  im=cut(path);mw=375 if len(paths)==2 else 515;mh=282
  im.thumbnail((mw,mh),Image.Resampling.LANCZOS)
  x=(w//2-im.width//2) if len(paths)==1 else (24 if i==0 else w-im.width-22)
  y=(h-im.height)//2+(8 if i else -4)
  shadow=Image.new('RGBA',im.size,(0,0,0,180));shadow.putalpha(im.getchannel('A').point(lambda a:int(a*.7)));layer=Image.new('RGBA',img.size);layer.alpha_composite(shadow,(x+8,y+10));img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(10)));img.alpha_composite(im,(x,y))
 out=art/(name+'.webp');img.convert('RGB').save(out,quality=88,method=6)
 return out.relative_to(root).as_posix()
pairs={
 'ba263c9f-d038-48bd-bca0-944f3ebdc5e9':('electrical',['GWCS-002','GWFP-001']),
 'f98e7589-20a0-4825-9707-2680d29e5cb6':('accessories',['GWSC-003','GWWC-003']),
 'owner-workshop-tools':('tools',['GWST-001','GWST-003']),
 'owner-marine':('marine',['GWSZ-022','GWMT-002']),
 'owner-trailer-towing':('trailer',['GWMT-165','GWTR-054']),
 'owner-body-exterior-spares':('body',['GWMR-005','GWMR-007']),
 'owner-engine-spares':('engine',['GWVF-054','GWTH-003']),
 'owner-brakes-clutch':('brakes',['GWRD-095','GWRD-091']),
 'owner-steering-suspension':('steering',['GWRD-108','GWRD-104']),
 'owner-hardware-fasteners':('hardware',['GWSG-057','GWSG-004']),
}
images={k:montage(name,[byref[x]['imageUrl'] for x in refs]) for k,(name,refs) in pairs.items()}
images[audioid]=montage('audio',['assets/kicker-46cxa4001.jpg','assets/kicker-47key5001.jpg'])
# Hero uses a custom racing-style parts collage, not invented vehicle stock or pricing.
montage('hero-left',[byref['GWCS-002']['imageUrl'],byref['GWVF-054']['imageUrl']])
montage('hero-right',['assets/kicker-46cxa4001.jpg',byref['GWMR-005']['imageUrl']])
fontdir=art/'fonts';fontdir.mkdir()
for family,weights in [('barlow-condensed',[(600,'normal'),(700,'normal'),(800,'normal'),(800,'italic'),(900,'italic')]),('barlow',[(400,'normal'),(500,'normal'),(600,'normal'),(700,'normal')])]:
 src=Path('node_modules/@fontsource')/family
 for w,style in weights:
  filename=f'{family}-latin-{w}-{style}.woff2';shutil.copyfile(src/'files'/filename,fontdir/filename)
 shutil.copyfile(src/'LICENSE',fontdir/(family+'-LICENSE.txt'))
shutil.copyfile('gw-reference-shell.css',art/'shell.css');shutil.copyfile('gw-reference-shell.js',art/'shell.js')
esc=lambda x:html.escape(str(x),quote=True)
order=['ba263c9f-d038-48bd-bca0-944f3ebdc5e9',audioid,'f98e7589-20a0-4825-9707-2680d29e5cb6','owner-engine-spares','owner-body-exterior-spares','owner-brakes-clutch','owner-steering-suspension','owner-marine','owner-trailer-towing','owner-workshop-tools','owner-hardware-fasteners']
labels={k:bycat[k]['name'] for k in order};labels[audioid]='Car Audio & Entertainment'
links={k:('preview-audio.html?department=Car%20Audio' if k==audioid else 'preview-category.html?id='+k) for k in order}
# Full responsive navigation has one common markup on every customer-facing content page.
nav=''.join(f'<a href="{esc(links[k])}">{esc(labels[k])}</a>' for k in order)
header='''<div class="gwUnifiedHeader"><div class="gwTopline"><span>ESTABLISHED SINCE 2012</span><span>29 Wattlebrook Crescent, Brookdale, Phoenix, Durban</span><a href="https://wa.me/27744884234">CALL / WHATSAPP · 074 4884 234</a></div><div class="gwMasthead"><a class="gwMasterLogo" href="index-new.html?ownerPreview=1" aria-label="Get Wired AutoWorx home"><img src="assets/gw-logo.png" alt="Get Wired AutoWorx"></a><div class="gwTrustHead"><span class="gwGold">★ 4.7</span><small>GOOGLE RATING</small></div><div class="gwTrustHead"><span>PRODUCT SPECIFIC</span><small>WARRANTY</small></div><div class="gwTrustHead"><span>NATIONWIDE</span><small>DELIVERY &amp; PICKUP</small></div><button class="gwUnifiedSearch" type="button" aria-label="Search for a part">⌕ FIND A PART</button><button class="gwUnifiedCart" type="button" aria-label="View shopping cart">CART <span data-gw-cart-count>0</span></button></div><nav class="gwUnifiedNav" aria-label="Main departments"><a class="gwHomeNav" href="index-new.html?ownerPreview=1">⌂ HOME</a>'''+nav+'''<a href="index-new.html?ownerPreview=1#featured">SPECIALS</a></nav></div>'''
footer='''<div class="gwUnifiedFooter"><a href="https://wa.me/27744884234"><small>CALL / WHATSAPP</small><strong>074 4884 234</strong></a><div><small>WORKSHOP &amp; PICKUP</small><b>29 Wattlebrook Crescent<br>Brookdale, Phoenix, Durban</b></div><div><small>NATIONWIDE DELIVERY</small><b>The Courier Guy / PEP PAXI<br>Installation services available</b></div><div class="gwFooterPolicy"><a href="terms-and-conditions.html">Terms &amp; Conditions</a><a href="returns-refunds.html">Returns &amp; Refunds</a><a href="privacy-policy.html">Privacy Policy</a></div><div class="gwFooterTag">GET WIRED...<br>KEEP YOU MOVING!</div></div>'''
hero='''<section class="gwReferenceHero"><div class="gwHeroLeft"></div><div class="gwHeroCopy"><p>BEST PRICES <em>•</em> BEST PRODUCTS <em>•</em> <span>GUARANTEED!</span></p><h1>GET WIRED <strong>AUTOWORX</strong></h1><div>YOUR ONE-STOP AUTOMOTIVE SHOPPING EXPERIENCE</div></div><div class="gwHeroRight"></div></section><div class="gwSearchBand"><button type="button" class="gwUnifiedSearch">⌕ FIND THE RIGHT PART</button><form id="gwReferenceSearch"><input aria-label="Part number, SKU, product or vehicle" placeholder="Enter part number, SKU, product or vehicle…" required><button type="submit" aria-label="Search catalogue">SEARCH →</button></form></div>'''
trust='''<div class="gwTrustBand"><span>✓ PRODUCT SPECIFIC WARRANTY</span><span>✓ NATIONWIDE DELIVERY</span><span>✓ PICKUP AVAILABLE</span><span>✓ INSTALLATION SERVICES AVAILABLE</span></div>'''
def frag(x):return BeautifulSoup(x,'html.parser')
def add_before_script(body,node):
 for el in body.find_all(recursive=False):
  if el.name=='script':el.insert_before(node);return
 body.append(node)
files=[]
for p in sorted(root.glob('*.html')):
 # Redirects and preview iframe wrappers do not represent separate content screens.
 s=p.read_text();soup=BeautifulSoup(s,'html.parser')
 if not soup.find('main'):continue
 if p.name in ('preview-asc-sample.html','product-image-treatment-pilot.html'):continue # internal QA only
 for old in soup.find_all('link',rel='stylesheet'):
  if old.get('href','').endswith(('gw-home-premium.css','gw-premium-shell.css')):old.decompose()
 body=soup.body
 body['class']=list(dict.fromkeys(body.get('class',[])+['gwReference', 'gwPageHome' if p.name=='index-new.html' else 'gwPageInner']))
 # Retain legacy header DOM for JS/cart event bindings, hide it visually. New header
 # uses same existing search/cart handlers; no backend changes or mock controls.
 for el in body.find_all(recursive=False):
  cls=el.get('class',[])
  if any(x in cls for x in ['top','header','nav','gw-top','gw-header','gw-nav','gw-mobile-nav','mobileNav']):el['class']=cls+['gwLegacyChrome']
  if el.name=='footer':el['class']=cls+['gwLegacyChrome']
 main=soup.find('main')
 main.insert_before(frag(header))
 # Footer appended after main rather than replacing policy pages or data.
 main.insert_after(frag(footer))
 if p.name=='index-new.html':
  for el in soup.select('#home > .hero, #home .gwIntro, #home > #services, #home > #approved-services, #home > #catalogueSearch'):
   el['class']=el.get('class',[])+['gwLegacyChrome']
  c=soup.select_one('#categories');assert c;c.insert_before(frag(hero));c.insert_after(frag(trust))
  title=c.select_one('.sectionTitle');title.h2.string='SHOP BY CATEGORY'
  tiles={a.find('a')['href']:a for a in c.select('.rootCategoryLink')}
  assert len(tiles)==11
  grid=c.select_one('#categoryGrid')
  for k in order:
   a=tiles[links[k]];a.extract()
   a.select_one('img')['src']=images[k];a.select_one('img')['alt']=labels[k]+' department illustration'
   a.select_one('b').string=labels[k].upper()
   a.select_one('small').decompose()
   a.select_one('i').string='›';grid.append(a)
  featured=soup.select_one('#featured');featured.select_one('h2').string='SPECIALS'
  # Remote images may fail. Keep only image-confirmed catalogue specials; browser
  # checks below require every shown image to load. Cache original exact assets
  # locally in workflow, without touching source catalogue records.
  soup.select_one('#featuredGrid')['class']=['gwSpecialGrid']
  cache=art/'specials';cache.mkdir(exist_ok=True)
  for card in featured.select('.gwSpecial'):
   img=card.find('img');src=img['src']
   if not src.startswith('https://'):continue
   item=next(x for x in audio if x['brand']==card['data-special-brand'] and x['modelNumber']==card['data-special-model'])
   assert item['imageUrl']==src
   data=None
   for attempt in range(3):
    try:
     req=urllib.request.Request(src,headers={'User-Agent':'Mozilla/5.0','Accept':'image/webp,image/png,image/jpeg,*/*'})
     with urllib.request.urlopen(req,timeout=18) as res:data=res.read()
     im=Image.open(io.BytesIO(data));im.load();assert im.width>=100 and im.height>=100
     break
    except Exception as e:data=None;print('SPECIAL_IMAGE_RETRY',item['modelNumber'],str(e)[:150]);time.sleep(1)
   if data is None:raise RuntimeError('Selected special has no verified image: '+item['modelNumber'])
   fmt=im.format.lower();ext='jpg' if fmt=='jpeg' else fmt
   assert ext in ['jpg','png','webp']
   dest=cache/(sha(src.encode())[:12]+'.'+ext);dest.write_bytes(data);img['src']=dest.relative_to(root).as_posix()
   print('SPECIAL_IMAGE_LOCAL',item['brand'],item['modelNumber'],sha(data),flush=True)

  # Fix direct return/search/cart paths (inner pages use shared actions).
  soup.select_one('#allProductsLink')['hidden']=''
  soup.select_one('#shopAllLink')['hidden']=''
 # Fix misleading older preview notice only, keep checkout disabled.
 notice=soup.find(id='gwPreviewNotice')
 if notice:notice.string='STORE PREVIEW • Confirm price and availability before ordering. Checkout and supplier submissions are disabled.'
 soup.head.append(frag('<link rel="stylesheet" href="assets/gw-shell/shell.css">'))
 body.append(frag('<script src="assets/gw-shell/shell.js"></script>'))
 p.write_text(str(soup));files.append(p.name)
assert 'index-new.html' in files and 'preview-category.html' in files and 'preview-audio-brand.html' in files and 'preview-audio-products.html' in files and 'checkout-v2.html' in files
q=root/'owner-preview.html';s=q.read_text();s=re.sub(r'previewBuild=[^"&]+','previewBuild=3726-reference-shell-v2',s,count=1);q.write_text(s)
q=root/'qa-build-result.json';d=json.loads(q.read_text());d.update(commit=os.environ['GITHUB_SHA'],reference_shell={'root_categories':11,'products':3726,'themed_content_pages':files,'baseline':m['commit']});q.write_text(json.dumps(d))
for n,d in m['files'].items():
 if n not in ['.htaccess','owner-preview.html','qa-build-result.json',*files]:assert sha((root/n).read_bytes())==d,n
print('SHARED_SHELL_ASSEMBLED',len(files),json.dumps(files),flush=True)
