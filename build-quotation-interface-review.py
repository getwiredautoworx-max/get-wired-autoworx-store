import hashlib,io,json,os,re,zipfile,shutil
from pathlib import Path
from bs4 import BeautifulSoup
root=Path('stocked-preview');mf=next(Path('baseline').rglob('release-manifest.json'));base=mf.parent;m=json.loads(mf.read_text())
assert m['commit']=='2c6881913013fab080c5887aa6f9f4480cf5a64c' and m['products']==3726
h=lambda b:hashlib.sha256(b).hexdigest()
raw=(base/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes();assert h(raw)==m['zip_sha256']
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 for n,d in m['files'].items():
  b=z.read(n);assert h(b)==d,n
  if n=='.htaccess':continue
  p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
source=Path('quote-source/assets')
for n in ['quotation-model.js','quotation-ui.js','quotation-ui.css']:shutil.copyfile(source/n,root/'assets'/n)
mapping=json.loads(Path('reviewed-catalogue-transfer/identity-map.json').read_text())
assert len(mapping)==len(set(mapping.values()))==3726 and all(re.fullmatch(r'GW-[0-9A-F]{8}',s) for s in mapping.values())
parts=json.loads((root/'assets/new-parts-review.json').read_text())['records'];audio=json.loads((root/'assets/audio-catalogue-primary-preview.json').read_text())['records']
catalogue=[dict(public_sku=mapping[p['publicSku']],reference=p['publicSku'],name=p['title'],display_price=None) for p in parts]
catalogue += [dict(public_sku=mapping[p['brand']+':'+p['modelNumber']],reference=p['brand']+':'+p['modelNumber'],name=p['title'],display_price=round(float(p['reviewPrice'])*100)) for p in audio]
assert len(catalogue)==len({p['public_sku'] for p in catalogue})==3726
assert set(p['public_sku'] for p in catalogue)==set(mapping.values())
(root/'assets/gw-quotation-catalogue.json').write_text(json.dumps(catalogue,ensure_ascii=False,separators=(',',':')))
entry="""(()=>{const map=MAP;const known=new Set(Object.values(map));window.gwQuoteHref=(p)=>{const ref=p.nativePart?p.public_sku:p.brand&&(p.modelNumber||p.specifications?.Model)?p.brand+':'+(p.modelNumber||p.specifications.Model):p.public_sku;const sku=Object.hasOwn(map,ref)?map[ref]:known.has(ref)?ref:null;return sku?'quotation-basket.html?add='+encodeURIComponent(sku):'quotation-basket.html'};window.gwOpenQuoteBasket=p=>{location.href=window.gwQuoteHref(p)};})();""".replace('MAP',json.dumps(mapping,separators=(',',':')))
(root/'assets/quotation-entry.js').write_text(entry)
touched=[]
for p in root.glob('*.html'):
 s=p.read_text()
 if 'class="gwUnifiedHeader"' not in s:continue
 s,n=re.subn(r'(<div class="gwTopline">.*?)(</div>)',r'\1<a class="gwQuoteLink" href="quotation-basket.html">QUOTATION BASKET</a>\2',s,count=1,flags=re.S)
 assert n==1,p
 s=s.replace('</head>','<link rel="stylesheet" href="assets/quotation-ui.css"><script src="assets/quotation-entry.js"></script></head>',1)
 s=s.replace("window.open(priceQuoteUrl(p),'_blank','noopener');","window.gwOpenQuoteBasket(p);")
 s=s.replace("'CHECK AVAILABILITY':'REQUEST PRICE'","'ADD TO BASKET':'ADD TO BASKET'").replace("!verified?'REQUEST PRICE':","!verified?'ADD TO BASKET':")
 if p.name=='preview-audio.html':
  old="\"<a class='quoteLink' target='_blank' rel='noopener' href='https://wa.me/27744884234?text=\"+encodeURIComponent(message)+\"'>CHECK AVAILABILITY</a>\""
  new="\"<a class='quoteLink' href='\"+safe(window.gwQuoteHref(p))+\"'>ADD TO BASKET</a>\""
  assert old in s;s=s.replace(old,new)
 p.write_text(s);touched.append(p.name)
assert len(touched)==15 and 'index-new.html' in touched
shell=root/'assets/gw-shell/shell.js';s=shell.read_text();old="function cart(){if(home()){const p=document.getElementById('cartPanel');if(p){p.classList.add('open');return}}go('cart')}";assert old in s;shell.write_text(s.replace(old,"function cart(){location.href='quotation-basket.html'}"))
template=BeautifulSoup((root/'checkout-v2.html').read_text(),'html.parser')
header=template.select_one('.gwUnifiedHeader');footer=template.select_one('.gwUnifiedFooter');assert header and footer
# Demo is clearly labeled and uses session-only fictional requests; never calls the live quotation API.
notice='<p class="gwQuoteNotice">OWNER PREVIEW — DEMONSTRATION ONLY. Real catalogue, simulated enquiries and quotations in this browser tab. No requests, customer data, orders or payments are sent to Supabase.</p>'
nav='<p><a class="gwQuoteNav" href="quotation-basket.html">CUSTOMER BASKET</a><a class="gwQuoteNav" href="owner-quotations.html">OWNER QUOTATIONS DEMO</a><a class="gwQuoteNav" href="index-new.html?ownerPreview=1">CONTINUE SHOPPING</a></p>'
customer='<section class="gwQuotePanel"><h2>YOUR BASKET (<span id="gwBasketCount">0</span>)</h2><div id="gwBasketRows"></div><p>All prices and stock must be confirmed. Quotation only — no purchase commitment.</p><button id="gwCreateEnquiry" type="button" disabled>CREATE DEMO ENQUIRY</button></section><section class="gwQuotePanel"><h2>FIND A PRODUCT</h2><label for="gwQuoteSearch">Search part number, model or product name</label><input id="gwQuoteSearch" type="search" placeholder="Search 3,726 reviewed products"><div id="gwQuoteResults"></div></section>'
for role,name in [('customer','quotation-basket.html'),('owner','owner-quotations.html')]:
 title='QUOTATION BASKET' if role=='customer' else 'OWNER QUOTATION DASHBOARD'
 body=f'<main><div class="gwQuoteApp" id="gwQuoteApp" data-mode="demo" data-role="{role}"><h1>{title}</h1>{notice}{nav}'+(customer if role=='customer' else '<p>Review the demo customer enquiries. Enter fictional confirmed values for this simulation only.</p>')+'<section class="gwQuotePanel"><h2>'+('YOUR QUOTATIONS' if role=='customer' else 'INCOMING QUOTATIONS')+'</h2><button id="gwQuoteRefresh" type="button">REFRESH</button><div id="gwQuoteList"></div></section><section class="gwQuotePanel" id="gwQuoteDetail" aria-live="polite"></section><p id="gwQuoteStatus" role="status" aria-live="polite"></p></div></main>'
 page='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>'+title+' | Get Wired AutoWorx</title><link rel="stylesheet" href="assets/gw-shell/shell.css"><link rel="stylesheet" href="assets/quotation-ui.css"></head><body class="gwReference gwPageInner">'+str(header)+body+str(footer)+'<script src="assets/gw-shell/shell.js"></script><script type="module" src="assets/quotation-ui.js"></script></body></html>'
 (root/name).write_text(page)
# Original preview guard is intentionally unchanged, byte for byte.
assert h((root/'owner-preview.html').read_bytes())==m['files']['owner-preview.html']
p=root/'qa-build-result.json';d=json.loads(p.read_text());d.update(commit=os.environ['GITHUB_SHA'],quote_review={'mode':'session-only-demo','canonical_products':3726,'no_live_writes':True});p.write_text(json.dumps(d))
for n,d in m['files'].items():
 if n not in ['.htaccess','qa-build-result.json','assets/gw-shell/shell.js',*touched]:assert h((root/n).read_bytes())==d,n
print('QUOTE_UI_APPROVED_ARTWORK_CATALOGUE_AND_PREVIEW_GUARD_PRESERVED',len(touched),3726,flush=True)
