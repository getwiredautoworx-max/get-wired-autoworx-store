"""Incremental final approved catalogue candidate and shared customer search; preserve verified 3508."""
"""Add ignition coils and independent cover categories to the published thermostat baseline."""
import hashlib,io,json,os,re,zipfile
from pathlib import Path,PurePosixPath
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from openpyxl import load_workbook
from PIL import Image
sha=lambda b:hashlib.sha256(b).hexdigest()
def clean(v):return str(v).strip() if v is not None else ''
def slug(s):return re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')
def pathcheck(n):
    p=PurePosixPath(n)
    assert not p.is_absolute() and '..' not in p.parts and '\\' not in n,n
    return p
def archive(pin):
    raw=(Path('source')/pin['path']).read_bytes()
    assert len(raw)==pin['size'] and hashlib.sha1(('blob %d\0'%len(raw)).encode()+raw).hexdigest()==pin['sha'],pin['path']
    return zipfile.ZipFile(io.BytesIO(raw))
def cross(wb):
    return {clean(v[0]):clean(v[1]) for v in wb['SKU Cross-Reference'].values if re.fullmatch(r'GW[A-Z0-9]+-\d{3}',clean(v[0]))}

cfg=json.loads(Path('covers-coils-pins.json').read_text())
review=json.loads(Path('editorial/regulator-hardware-editorial-review.json').read_text())
assert review['source_commit']==cfg['source'] and review['publication_authorized'] is False
candidate={p['publicSku']:p for p in review['candidates']}
assert len(candidate)==335
assert Counter(k.split('-')[0] for k in candidate)=={'GWRG':114,'GWSG':221}
base=Path('baseline');m=json.loads((base/'release-manifest.json').read_text());arc=base/'Get-Wired-AutoWorx-Axxess-full-store.zip'
assert m['commit']=='7f5039e09e96001f8d91f419de8d56c7e3c91197' and m['products']==3508 and m['asc']==2889 and m['audio']==619 and m['preview_only']
assert sha(arc.read_bytes())==m['zip_sha256']
out=Path('stocked-preview');out.mkdir()
with zipfile.ZipFile(arc) as z:
    assert z.testzip() is None and len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(m['files'])
    for n in z.namelist():
        p=pathcheck(n);raw=z.read(n);assert sha(raw)==m['files'][n],n
        if n=='.htaccess':continue
        assert not any(x.startswith('.') for x in p.parts)
        f=out/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(raw)
payload=out/'assets/new-parts-review.json';data=json.loads(payload.read_text());rows=data['records'];old={p['publicSku']:p for p in rows}
assert len(rows)==len(old)==2889 and not set(old)&set(candidate)
marker=json.loads((out/'qa-build-result.json').read_text());assert marker['commit']==m['commit'] and sha(payload.read_bytes())==marker['new_parts']['catalogue_sha256']
tp=out/'assets/category-tree.json';tax=json.loads(tp.read_text());cats=tax['categories'];by={c['id']:c for c in cats};assert len(by)==len(cats)
def node(name,parent,art):
    matches=[c for c in cats if c['parent_id']==parent and clean(c['name']).casefold()==name.casefold()]
    assert len(matches)<=1,(name,parent)
    if matches:c=matches[0]
    else:
        key=(parent+'-' if parent else 'owner-')+slug(name)
        if key in by:key+='-'+sha((name+'|'+str(parent)).encode())[:8]
        assert key not in by
        c={'id':key,'name':name,'parent_id':parent,'slug':slug(name),'active':True,'sort_order':50,'direct_active_products':0}
        cats.append(c);by[key]=c
    c['active']=True
    if not c.get('imageUrl'):c['imageUrl']=art
    return c
def leaf_for(path,art):
    parent=None;node_result=None
    for i,name in enumerate(path):
        c=node(name,parent,art)
        if c.get('direct_active_products',0)>0:
            # Existing direct-listing category stays a leaf; never hide prior products behind a new branch.
            assert not any(x['parent_id']==c['id'] and x.get('direct_active_products',0)>0 for x in cats),c['name']
            c['nativeParts']=True
            return c
        parent=c['id'];node_result=c
        if i<len(path)-1:
            assert not c.get('nativeParts'),c['name']
            c['nativeBranch']=True
    if any(x['parent_id']==node_result['id'] for x in cats):
        node_result=node('Other '+path[-1],node_result['id'],art)
    node_result['nativeParts']=True
    return node_result

identities={};bycode=defaultdict(set);images={};source_rows={}
for pin in cfg['archives']:
    with archive(pin) as z:
        for n in z.namelist():
            pathcheck(n)
            if n.lower().endswith('.png') and Path(n).stem in candidate:
                sku=Path(n).stem;assert sku not in images;images[sku]=z.read(n)
            if not n.lower().endswith('.xlsx'):continue
            wb=load_workbook(io.BytesIO(z.read(n)),read_only=True,data_only=True)
            for sku,code in cross(wb).items():
                assert code and sku not in identities
                identities[sku]=code.casefold();bycode[code.casefold()].add(sku)
            if 'Regulators_Store_Upload' in n or 'Stainless_And_Galvanised_Store_Upload' in n:
                vals=list(wb['Store Upload'].values)
                for v in vals[3:]:
                    if not v[0]:continue
                    d=dict(zip(vals[2],v));sku=clean(d['Get Wired SKU'])
                    if sku in candidate:
                        assert sku not in source_rows;source_rows[sku]=d
            wb.close()
assert len(identities)==4115 and set(candidate)==set(images)==set(source_rows)
policy=json.loads(Path('source/catalogue-policies/asc-regulators.json').read_text())
reg={p['sourceSubcategory']:p for p in policy['routing']}
PRICE='Price On Request due to Limited Stock and Availability'
new=[];holds={};counts=Counter();jobs=[]
for sku,p in sorted(candidate.items()):
    d=source_rows[sku];raw=images[sku];sub=clean(d['Subcategory']);code=identities[sku]
    assert sha(raw)==p['source_image_sha256'] and len(bycode[code])==1
    assert d['Selling Price'] is None and d['Stock Quantity'] is None and d['Price Display']==PRICE and d['Availability Status']=='Confirmation Required'
    assert p['priceDisplay']==PRICE and p['availabilityDisplay']=='Availability to confirm'
    assert p['fitment']=={} and p['specifications']=={}
    with Image.open(io.BytesIO(raw)) as im:assert im.mode=='RGBA' and im.size==(800,800);im.verify()
    with Image.open(io.BytesIO(raw)) as im:lo,hi=im.getchannel('A').getextrema();assert lo==0 and hi>0
    def safe(v):
        return re.sub(r'\s+',' ',re.sub(r'Accessories Spares Centre(?: \(Pty\) Ltd)?','',re.sub(r'(?<!\w)'+re.escape(code)+r'(?!\w)','',clean(v),flags=re.I),flags=re.I)).strip(' ,;')
    title=safe(d['Product Name']);desc=safe(d['Product Description'])
    if not title or not desc:holds[sku]='Incomplete public description';continue
    # Owner-approved regulator routes; keep provisional general hardware source-group
    # labels out of the product title and never assert material grade from a heading.
    if sku.startswith('GWRG-'):
        r=reg[sub];assert r['department']==p['department'] and not r.get('status')
        path=[r['department'],r['category']]
    else:
        # Existing department routes may be used only when source title corroborates
        # application. Otherwise use the already proposed general hardware department.
        # Avoid publishing load-bearing / vehicle safety products even if a keyword
        # filter failed to catch their source text.
        text=title+' '+desc+' '+sub
        if re.search(r'\b(?:load|lifting|hoist|pulley|shackle|winch|towing|coupl(?:er|ing)|anchor|pressure|gas|brake|seat.?belt|steering|wheel stud|rigging|turnbuckle|mooring|chain|wire rope|eye bolt|eye fitting|snap hook|carabiner|swivel|ladder|handrail)\b',text,re.I):
            holds[sku]='Safety or load-bearing application requires source corroboration';continue
        category=re.sub(r'^(?:Stainless Steel|Galvanised Steel)\s*[—–-]\s*','',sub,flags=re.I)
        if p['department']!='Hardware & Fasteners':
            holds[sku]='Department routing needs direct source corroboration';continue
        if not re.search(r'\b(?:hinges?|clamps?|fasteners?|bolts?|nuts?|screws?|washers?|brackets?|handles?|clips?|latches?|pulls?|holders?|hardware)\b',category,re.I):
            holds[sku]='Hardware product type not sufficiently specific';continue
        path=['Hardware & Fasteners',category]
    img='assets/new-parts/'+sku+'.webp';dest=out/img;assert not dest.exists()
    c=leaf_for(path,img);c['direct_active_products']+=1
    new.append({'publicSku':sku,'category':path[1],'subcategory':path[-1],'categoryId':c['id'],'title':title,'description':desc,'brand':'','specifications':{},'fitment':{},'imageUrl':img,'priceDisplay':PRICE,'availabilityDisplay':'Availability to confirm','warranty':'Product specific warranty'})
    counts[sku.split('-')[0]]+=1;jobs.append((dest,raw))
def convert(job):
    dest,raw=job
    with Image.open(io.BytesIO(raw)) as im:im.save(dest,'WEBP',quality=88,method=4)
    with Image.open(dest) as im:assert im.size==(800,800);im.verify()
with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(convert,jobs))
assert len(new)+len(holds)==335
assert counts['GWRG']==114
rows.extend(new);total=len(rows)+619
assert len({p['publicSku'] for p in rows})==len(rows)
assert all(old[p['publicSku']]==p for p in rows if p['publicSku'] in old)
assert sum(c['direct_active_products'] for c in cats)==total
data['records']=sorted(rows,key=lambda p:p['publicSku']);payload.write_text(json.dumps(data,ensure_ascii=False));tp.write_text(json.dumps(tax,ensure_ascii=False))
# Port only the reviewed search functions and the existing Find a Part result ranker.
f=out/'index-new.html';h=f.read_text()
start=h.index('function search(q){')
end=h.index("document.addEventListener('click'",start)
assert 'const scored=products.map' in h[start:end] and 'show(scored)' in h[start:end]
h=h[:start]+Path('shared-search-patch.js').read_text()+h[end:]
start=h.index('const matches=all.map(p=>',h.index('window.runPartSearch=function(){'))
end=h.index('if(!matches.length)',start)
assert 'terms.every' in h[start:end]
h=h[:start]+'const matches=window.gwRankCatalogueProducts(all,q).map(p=>({p}));'+h[end:]
h=h.replace('No exact catalogue match found. Try another term','No catalogue match found. Try another term')
f.write_text(h)
marker.update(commit=os.environ['GITHUB_SHA'],baseline_commit=m['commit'])
marker['new_parts'].update(review_records=len(rows),total_native_products=total,catalogue_sha256=sha(payload.read_bytes()),categories=dict(Counter(p['category'] for p in rows)))
marker['regulator_hardware_intake']={'counts':dict(counts),'added':len(new),'held':len(holds),'shared_search':True}
(out/'qa-build-result.json').write_text(json.dumps(marker))
changed={'assets/new-parts-review.json','assets/category-tree.json','qa-build-result.json','index-new.html','.htaccess'}
for n,digest in m['files'].items():
    if n not in changed:assert sha((out/n).read_bytes())==digest,n
Path('consolidated-intake-audit.json').write_text(json.dumps({'counts':dict(counts),'added':len(new),'asc':len(rows),'audio':619,'total':total,'holds':holds,'previously_held':205,'source_records':540},indent=2))
print('FINAL_ASC_INTAKE_PASS',dict(counts),'TOTAL',total,'ADDITIONAL_HELD',len(holds),flush=True)
