import json,html,re,os,zipfile,hashlib
from pathlib import Path
root=Path('stocked-preview');base=Path('baseline')
m=json.loads((base/'release-manifest.json').read_text())
assert m['products']==3726 and m['commit']=='94bafb961af98a32c872ffe69b1ffdde57f07379'
archive=base/'Get-Wired-AutoWorx-Axxess-full-store.zip'
h=lambda b:hashlib.sha256(b).hexdigest()
assert h(archive.read_bytes())==m['zip_sha256']
with zipfile.ZipFile(archive) as z:
 for name,digest in m['files'].items():
  data=z.read(name);assert h(data)==digest,name
  if name=='.htaccess':continue
  p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
p=root/'index-new.html';s=p.read_text()
cats=json.loads((root/'assets/category-tree.json').read_text())['categories']
parts=json.loads((root/'assets/new-parts-review.json').read_text())['records']
audio=json.loads((root/'assets/audio-catalogue-primary-preview.json').read_text())['records']
assert len(parts)==3107 and len(audio)==619
byid={c['id']:c for c in cats};audioid='1a13bc42-4f54-44f6-9658-36d141b77f4b'
counts={c['id']:0 for c in cats}
for row in parts:
 k=row['categoryId'];seen=set()
 while k:
  assert k not in seen and k in byid
  seen.add(k);counts[k]+=1;k=byid[k]['parent_id']
counts[audioid]+=len(audio)
roots=sorted((c for c in cats if c['parent_id'] is None and c['active'] and counts[c['id']]),key=lambda c:(c.get('sort_order',0),c['name']))
assert len(roots)==11 and sum(counts[c['id']] for c in roots)==3726
esc=lambda x:html.escape(str(x),quote=True)
links=[]
for c in roots:
 k=c['id'];name='Car Audio & Video' if k==audioid else c['name']
 href='preview-audio.html?department=Car%20Audio' if k==audioid else 'preview-category.html?id='+k
 img=audio[0]['imageUrl'] if k==audioid else c.get('imageUrl');assert img
 links.append('<div class="catWrap rootCategoryLink"><a class="catBtn catalogueLink" href="'+esc(href)+'"><span class="catArt"><img src="'+esc(img)+'" alt="'+esc(name)+'" loading="lazy"></span><span class="catContent"><b>'+esc(name)+'</b><small>'+str(counts[k])+' products · Browse '+('brands and product types' if k==audioid else 'subcategories')+'</small><i>OPEN CATEGORY →</i></span></a></div>')
old='<div class="cats" id="categoryGrid"><div class="searchStatus">Loading categories…</div></div>'
assert s.count(old)==1;s=s.replace(old,'<div class="cats" id="categoryGrid">'+''.join(links)+'</div>')
a=s.index('function renderCats(){');b=s.index('\nlet currentShopList=',a)
s=s[:a]+"function renderCats(){ /* Verified release root cards are static; asynchronous product loading cannot hide them. */ }"+s[b:]
old='let products=[],categories=[],cart=';assert s.count(old)==1
s=s.replace(old,'let products=[],categories='+json.dumps(cats,separators=(',',':')).replace('<','\\u003c')+',cart=',1)
a=s.index('const snapshot=async()=>');b=s.index(';const hasCompleteTree=',a);s=s[:a]+'const snapshot=async()=>categories'+s[b:]
for file,key in [('auto-electrical-owner-preview.json','products'),('audio-catalogue-secondary-preview.json','records'),('product-image-treatment-sample.json','records')]:assert not json.loads((root/'assets'/file).read_text())[key]
a=s.index('const previewProductData=async()=>');b=s.index(';const productTask=',a);s=s[:a]+'const previewProductData=async()=>[]'+s[b:]
old="const partsResponse=await fetch('assets/new-parts-review.json',{cache:'no-store'});\n if(!partsResponse.ok)throw Error('Parts catalogue unavailable');\n const partRows=(await partsResponse.json()).records;"
assert s.count(old)==1
s=s.replace(old,"let partRows;for(let attempt=0;attempt<3;attempt++){try{const res=await fetch('assets/new-parts-review.json',{cache:'no-store',signal:AbortSignal.timeout(20000)});if(!res.ok)throw Error('Parts catalogue unavailable');const data=await res.json();if(!Array.isArray(data.records)||data.records.length!==3107)throw Error('Incomplete parts catalogue');partRows=data.records;break}catch(e){if(attempt===2){document.getElementById('shop').classList.add('visible');document.getElementById('shopResultCount').textContent='Product listings could not load. Refresh to retry; all category links remain available.';return}await new Promise(r=>setTimeout(r,500*(attempt+1)))}}")
# Preserve root cards even if legacy audio data is unavailable.
p.write_text(s);q=root/'owner-preview.html';s=q.read_text();s,n=re.subn(r'previewBuild=[^"&]+','previewBuild=3726-category-recovery-v1',s,count=1);assert n==1;q.write_text(s)
q=root/'qa-build-result.json';d=json.loads(q.read_text());d.update(commit=os.environ['GITHUB_SHA'],category_recovery={'roots':11,'products':3726,'baseline':m['commit']});q.write_text(json.dumps(d))
for n,digest in m['files'].items():
 if n not in ['.htaccess','index-new.html','owner-preview.html','qa-build-result.json']:assert h((root/n).read_bytes())==digest,n
print('STATIC_ROOTS_VERIFIED',[(c['name'],counts[c['id']]) for c in roots],flush=True)
