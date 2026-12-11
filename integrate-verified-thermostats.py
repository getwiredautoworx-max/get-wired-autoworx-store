"""Incremental verified-only thermostat intake; preserve the full previous public release."""
import hashlib,io,json,os,re,zipfile
from pathlib import Path,PurePosixPath
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from openpyxl import load_workbook
from PIL import Image
sha=lambda b:hashlib.sha256(b).hexdigest()
def clean(v):return str(v).strip() if v is not None else ''
def slug(s):return re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')
def safe_path(n):
    p=PurePosixPath(n)
    assert not p.is_absolute() and '..' not in p.parts and '\\' not in n,n
    return p
C=json.loads(Path('thermostat-source-pins.json').read_text())
policy=json.loads(Path('source/catalogue-policies/asc-thermostats-verified.json').read_text())
expected=set(policy['retainedSkus'])
assert len(expected)==179 and not expected.intersection(policy['excludedSkus'])
assert {(x['sha'],x['size']) for x in C['filtered']}=={(x['gitBlob'],x['bytes']) for x in policy['approvedIntakeArchives']}
def pinned_archive(p):
    raw=(Path('source')/p['path']).read_bytes()
    assert len(raw)==p['size'] and hashlib.sha1(('blob %d\0'%len(raw)).encode()+raw).hexdigest()==p['sha'],p['path']
    return zipfile.ZipFile(io.BytesIO(raw))
def cross_reference(wb):
    return {clean(v[0]):clean(v[1]) for v in wb['SKU Cross-Reference'].values if re.fullmatch(r'GW[A-Z]+-\d{3}',clean(v[0]))}
prior_skus={};prior_codes=set()
for pin in C['prior']:
    with pinned_archive(pin) as z:
        for n in z.namelist():
            safe_path(n)
            if not n.lower().endswith('.xlsx'):continue
            wb=load_workbook(io.BytesIO(z.read(n)),read_only=True,data_only=True)
            for sku,code in cross_reference(wb).items():
                assert sku not in prior_skus and code,sku
                prior_skus[sku]=code.casefold();prior_codes.add(code.casefold())
            wb.close()
assert len(prior_skus)==2985, len(prior_skus)
# Restore last verified release including the latest policy overlay.
base=Path('baseline')
manifest=json.loads((base/'release-manifest.json').read_text())
archive=base/'Get-Wired-AutoWorx-Axxess-full-store.zip'
assert manifest['commit']=='9936758d2893feeacff76da99613b2a78a428803' and manifest['products']==2758 and manifest['asc']==2139 and manifest['audio']==619 and manifest['preview_only']
assert sha(archive.read_bytes())==manifest['zip_sha256']
out=Path('stocked-preview');out.mkdir()
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None and set(z.namelist())==set(manifest['files']) and len(z.namelist())==len(set(z.namelist()))
    for n in z.namelist():
        p=safe_path(n);raw=z.read(n);assert sha(raw)==manifest['files'][n],n
        if n=='.htaccess':continue
        assert not any(x.startswith('.') for x in p.parts)
        assert n=='_headers' or p.suffix.lower() in {'.html','.js','.css','.json','.png','.jpg','.jpeg','.webp','.gif','.svg','.ico','.woff','.woff2','.txt'}
        f=out/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(raw)
payload=out/'assets/new-parts-review.json';data=json.loads(payload.read_text());rows=data['records']
base_skus={p['publicSku'] for p in rows}
assert len(rows)==len(base_skus)==2139 and base_skus<=set(prior_skus)
assert not base_skus.intersection(expected)
marker=json.loads((out/'qa-build-result.json').read_text())
assert marker['commit']==manifest['commit'] and sha(payload.read_bytes())==marker['new_parts']['catalogue_sha256']
taxonomy=out/'assets/category-tree.json';tax=json.loads(taxonomy.read_text());cats=tax['categories'];by={c['id']:c for c in cats}
assert len(by)==len(cats)
def node(cid,name,parent,art=None,branch=False):
    matching=[c for c in cats if c.get('parent_id')==parent and clean(c.get('name')).casefold()==name.casefold()]
    assert len(matching)<=1,(name,parent)
    c=matching[0] if matching else by.get(cid)
    if c is None:
        c={'id':cid,'name':name,'parent_id':parent,'slug':slug(name),'active':True,'sort_order':50,'direct_active_products':0}
        cats.append(c);by[cid]=c
    assert c['parent_id']==parent and c['name']==name
    c['active']=True
    if art and not c.get('imageUrl'):c['imageUrl']=art
    if branch:
        assert not c.get('nativeParts') and c.get('direct_active_products',0)==0,(name,'conflicting existing leaf')
        c['nativeBranch']=True
    return c
engine=node('owner-engine-spares','Engine Spares',None,branch=True)
route={r['sourceCategory']:r for r in policy['categoryRouting']}
PRICE=policy['policy']['priceDisplay']
members={}
for pin in C['filtered']:
    with pinned_archive(pin) as z:
        assert z.testzip() is None
        for f in z.infolist():
            if f.is_dir():continue
            p=safe_path(f.filename)
            if p.suffix.lower()=='.txt':continue
            assert p.suffix.lower() in ('.xlsx','.png') and f.filename not in members and f.file_size<20_000_000
            members[f.filename]=z.read(f)
workbooks=[n for n in members if n.endswith('.xlsx')]
assert len(workbooks)==2
seen=set();codes=set();used=set();hashes=set();counts=Counter();added=[];jobs=[]
for name in workbooks:
    wb=load_workbook(io.BytesIO(members[name]),read_only=True,data_only=True)
    cross=cross_reference(wb);vals=list(wb['Store Upload'].values)
    folder=name.split('/')[0];book_seen=set()
    for v in vals[3:]:
        if not v[0]:continue
        d=dict(zip(vals[2],v));sku=clean(d['Get Wired SKU']);code=cross[sku];normalized=code.casefold()
        assert sku in expected and sku not in seen and sku not in prior_skus and normalized not in prior_codes and normalized not in codes,(sku,'canonical collision')
        assert code and d['Selling Price'] is None and d['Stock Quantity'] is None and d['Price Display']==PRICE and d['Availability Status']=='Confirmation Required',sku
        seen.add(sku);book_seen.add(sku);codes.add(normalized)
        relsrc=folder+'/'+clean(d['Image Path'])
        assert relsrc==folder+'/Images/'+sku+'.png' and relsrc in members and relsrc not in used,sku
        raw=members[relsrc];used.add(relsrc);digest=sha(raw);assert digest not in hashes,sku;hashes.add(digest)
        with Image.open(io.BytesIO(raw)) as im:
            assert im.mode=='RGBA' and im.size==(800,800),sku
            im.verify()
        with Image.open(io.BytesIO(raw)) as im:
            lo,hi=im.getchannel('A').getextrema();assert lo==0 and hi>0,sku
        def safe(v):
            v=clean(v)
            v=re.sub(r'(?<!\w)'+re.escape(code)+r'(?!\w)','',v,flags=re.I)
            v=re.sub(r'Accessories Spares Centre(?: \(Pty\) Ltd)?','',v,flags=re.I)
            return re.sub(r'\s+',' ',v).strip(' ,;')
        title=safe(d['Product Name']);desc=safe(d['Product Description']);sub=safe(d['Subcategory'])
        assert title and desc and sub and not re.search(r'\b(?:discontinu(?:ed|ation)|discon|obsolete)\b',title+' '+desc,re.I),sku
        sourcecat=clean(d['Category']);r=route[sourcecat]
        image='assets/new-parts/'+sku+'.webp'
        group=node(r['id'],r['name'],engine['id'],image,branch=True)
        # Preserve original source subtype, including a same-named type, as a leaf.
        leaf=node(group['id']+'-'+slug(sub),sub,group['id'],image)
        assert not any(c['parent_id']==leaf['id'] for c in cats),leaf['id']
        leaf['nativeParts']=True;leaf['direct_active_products']+=1
        engine.setdefault('imageUrl',image)
        # Only filtered workbook evidence is displayed; do not imply OEM fitment.
        specs={k:safe(d.get(k)) for k in ('Technical Specifications','Dimensions','Voltage','Wattage','Product Type') if safe(d.get(k))}
        fit={k:safe(d.get(k)) for k in ('Vehicle Make','Vehicle Model','Vehicle Year Range','Engine Compatibility') if safe(d.get(k))}
        added.append({'publicSku':sku,'category':r['name'],'subcategory':sub,'categoryId':leaf['id'],'title':title,'description':desc,'brand':safe(d.get('Brand')),'specifications':specs,'fitment':fit,'imageUrl':image,'priceDisplay':PRICE,'availabilityDisplay':'Availability to confirm','warranty':'Product specific warranty'})
        counts[sourcecat]+=1;jobs.append((image,raw))
    assert book_seen==set(cross)
    wb.close()
assert seen==expected and len(codes)==179 and used=={n for n in members if n.endswith('.png')}
assert dict(counts)==policy['retainedCategoryCounts'],counts
def convert(job):
    rel,raw=job;dest=out/rel;assert not dest.exists(),rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    with Image.open(io.BytesIO(raw)) as im:im.save(dest,'WEBP',quality=88,method=4)
    with Image.open(dest) as im:
        assert im.size==(800,800)
        im.verify()
with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(convert,jobs))
rows.extend(added)
assert len(rows)==2318 and len({p['publicSku'] for p in rows})==2318
assert sum(c['direct_active_products'] for c in cats)==2937
data['records']=sorted(rows,key=lambda p:p['publicSku']);payload.write_text(json.dumps(data,ensure_ascii=False))
taxonomy.write_text(json.dumps(tax,ensure_ascii=False))
# Extend existing root lists, preserving every other route and the existing shell.
f=out/'index-new.html';h=f.read_text();a="'owner-body-exterior-spares'];"
assert h.count(a)==1
h=h.replace(a,"'owner-body-exterior-spares',"+repr(engine['id'])+"];")
f.write_text(h)
f=out/'preview-category.html';h=f.read_text();a="['Body & Exterior Spares','owner-body-exterior-spares']];"
assert h.count(a)==1
h=h.replace(a,"['Body & Exterior Spares','owner-body-exterior-spares'],['Engine Spares',"+repr(engine['id'])+"]];")
f.write_text(h)
marker.update(commit=os.environ['GITHUB_SHA'],baseline_commit=manifest['commit'])
marker['new_parts'].update(review_records=len(rows),total_native_products=2937,catalogue_sha256=sha(payload.read_bytes()),categories=dict(Counter(p['category'] for p in rows)))
marker['thermostat_intake']={'approved':179,'counts':dict(counts),'source_commit':C['source']}
(out/'qa-build-result.json').write_text(json.dumps(marker))
changed={'assets/new-parts-review.json','assets/category-tree.json','index-new.html','preview-category.html','qa-build-result.json','.htaccess'}
for n,digest in manifest['files'].items():
    if n not in changed:assert sha((out/n).read_bytes())==digest,n
Path('thermostat-audit.json').write_text(json.dumps({'counts':dict(counts),'added':179,'asc':2318,'audio':619,'total':2937,'source':C['source'],'retained_skus':sorted(seen)},indent=2))
print('THERMOSTAT_EXACT_ALLOWLIST_PASS',dict(counts),'TOTAL',2937,flush=True)
