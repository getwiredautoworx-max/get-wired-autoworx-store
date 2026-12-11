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
    return {clean(v[0]):clean(v[1]) for v in wb['SKU Cross-Reference'].values if re.fullmatch(r'GW[A-Z]+-\d{3}',clean(v[0]))}
cfg=json.loads(Path('covers-coils-pins.json').read_text())
P=Path('source/catalogue-policies')
covers=json.loads((P/'asc-seat-steering-covers.json').read_text())
coils=json.loads((P/'asc-d9-coils-renault-suzuki-intake.json').read_text())['stats']['Ignition_Coils_Special']
allow=set(coils['candidateSkuAllowlist'])
assert len(allow)==118
groups={'covers':covers['source']['parts'],'coils':coils['packages']}
selected={k:[p for p in cfg['archives'] if p['sha'] in {v['gitBlob'] for v in pins}] for k,pins in groups.items()}
for k,pins in groups.items():assert {(p['sha'],p['size']) for p in selected[k]}=={(v['gitBlob'],v['bytes']) for v in pins}
# Scan all canonical source identities, including held products, to prevent revival or duplication.
identities={};bycode=defaultdict(set)
for pin in cfg['archives']:
    with archive(pin) as z:
        for n in z.namelist():
            pathcheck(n)
            if not n.lower().endswith('.xlsx'):continue
            wb=load_workbook(io.BytesIO(z.read(n)),read_only=True,data_only=True)
            for sku,code in cross(wb).items():
                assert code and sku not in identities,sku
                identities[sku]=code.casefold();bycode[code.casefold()].add(sku)
            wb.close()
# Restore exact package and preserve previous catalogue and policies.
base=Path('baseline');m=json.loads((base/'release-manifest.json').read_text());arc=base/'Get-Wired-AutoWorx-Axxess-full-store.zip'
assert m['commit']=='9cab96f48e074906fde1a93fee3ed764c77a0b5a' and m['products']==2937 and m['asc']==2318 and m['audio']==619 and m['preview_only']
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
assert len(old)==len(rows)==2318 and set(old)<=set(identities)
marker=json.loads((out/'qa-build-result.json').read_text());assert marker['commit']==m['commit'] and sha(payload.read_bytes())==marker['new_parts']['catalogue_sha256']
tp=out/'assets/category-tree.json';tax=json.loads(tp.read_text());cats=tax['categories'];by={c['id']:c for c in cats};assert len(by)==len(cats)
def node(cid,name,parent,art=None):
    match=[c for c in cats if c['parent_id']==parent and clean(c['name']).casefold()==name.casefold()]
    assert len(match)<=1,(name,parent)
    c=match[0] if match else by.get(cid)
    if c is None:
        c={'id':cid,'name':name,'parent_id':parent,'slug':slug(name),'active':True,'sort_order':50,'direct_active_products':0}
        cats.append(c);by[cid]=c
    assert c['parent_id']==parent and c['name']==name,(name,c)
    c['active']=True
    if art and not c.get('imageUrl'):c['imageUrl']=art
    return c
auto=by['ba263c9f-d038-48bd-bca0-944f3ebdc5e9'];care=by[covers['department']['id']]
assert auto['name']=='Auto Electrical Spares' and auto['parent_id'] is None and care['name']==covers['department']['name']
seatid=covers['categories'][0]['id']
if seatid in by:
    c=by[seatid];assert c['parent_id']==care['id'] and c['name'] in ('Seat Covers & Interior Accessories','Seat Covers') and c['direct_active_products']==0 and not any(x['parent_id']==seatid and x['direct_active_products']>0 for x in cats)
    assert not any(p['categoryId']==seatid for p in rows)
    c.update(name='Seat Covers',slug='seat-covers')
PRICE='Price On Request due to Limited Stock and Availability'
seat_holds={f'GWSC-{n:03}' for n in [60,61,62,63,76,77,78,79,91,92,93,74,75,99,89,107]}
held={};counts=Counter();new=[];jobs=[];seen=set();hashes=set();newcodes=set()
for kind,pins in selected.items():
    members={}
    for pin in pins:
        with archive(pin) as z:
            assert z.testzip() is None
            for f in z.infolist():
                if f.is_dir():continue
                p=pathcheck(f.filename)
                if p.suffix.lower()=='.txt':continue
                assert p.suffix.lower() in ('.xlsx','.png') and f.filename not in members and f.file_size<20_000_000
                members[f.filename]=z.read(f)
    books=[n for n in members if n.endswith('.xlsx')];assert len(books)==1
    book=books[0];folder=book.split('/')[0];wb=load_workbook(io.BytesIO(members[book]),read_only=True,data_only=True)
    refs=cross(wb);vals=list(wb['Store Upload'].values);used=set();bookseen=set()
    assert len(refs)==(107 if kind=='covers' else 189)
    qa=defaultdict(set)
    for q in wb['Quality Assurance'].values:
        if clean(q[0]) in refs:qa[clean(q[0])].add(clean(q[2]))
    for v in vals[3:]:
        if not v[0]:continue
        d=dict(zip(vals[2],v));sku=clean(d['Get Wired SKU']);code=refs[sku];norm=code.casefold()
        assert sku not in seen and sku not in old and identities[sku]==norm
        seen.add(sku);bookseen.add(sku)
        assert d['Selling Price'] is None and d['Stock Quantity'] is None and d['Price Display']==PRICE and d['Availability Status']=='Confirmation Required',sku
        n=folder+'/'+clean(d['Image Path']);assert n==folder+'/Images/'+sku+'.png' and n in members and n not in used,sku
        raw=members[n];used.add(n)
        with Image.open(io.BytesIO(raw)) as im:
            assert im.mode=='RGBA' and im.size==(800,800),sku
            im.verify()
        with Image.open(io.BytesIO(raw)) as im:
            lo,hi=im.getchannel('A').getextrema();assert lo==0 and hi>0,sku
        reason=None
        if kind=='coils' and sku not in allow:reason='Existing canonical or prior QA hold'
        if kind=='covers':
            if sku in seat_holds:reason='Prior image/OCR/size hold'
            elif qa[sku]-{'Identical Description for Distinct SKUs'}:reason='Source review'
            elif d['Verification Status']!='Verified' and not qa[sku]:reason='Unspecified review'
        if len(bycode[norm])>1 or norm in newcodes:reason='Canonical identity overlap'
        if re.search(r'\b(?:discontinu(?:ed|ation)|discon|obsolete)\b',' '.join(clean(x) for x in v),re.I):reason='Discontinued'
        if reason:held[sku]=reason;continue
        def safe(v):
            v=clean(v)
            v=re.sub(r'(?<!\w)'+re.escape(code)+r'(?!\w)','',v,flags=re.I)
            v=re.sub(r'Accessories Spares Centre(?: \(Pty\) Ltd)?','',v,flags=re.I)
            return re.sub(r'\s+',' ',v).strip(' ,;')
        title=safe(d['Product Name']);desc=safe(d['Product Description']);sub=safe(d['Subcategory'])
        assert title and desc and sub,sku
        digest=sha(raw)
        if digest in hashes:held[sku]='Duplicate selected image';continue
        hashes.add(digest);newcodes.add(norm)
        img='assets/new-parts/'+sku+'.webp'
        if kind=='covers':
            c=covers['categories'][0 if int(sku[-3:])<=55 else 1]
            assert sub in {x['sourceSubcategory'] for x in c['subcategories']},(sku,sub)
            category=c['name'];parent=care['id'];cid=c['id']
        else:
            category='Ignition Coils';parent=auto['id'];cid='owner-ignition-coils'
        group=node(cid,category,parent,img)
        # If an existing group already contains direct listings, retain them and expose via a leaf.
        if group.get('direct_active_products',0)>0 and not group.get('nativeBranch'):
            raise AssertionError(('existing group needs explicit migration',category))
        assert not group.get('nativeParts'),category
        group['nativeBranch']=True
        leaf=node(group['id']+'-'+slug(sub),sub,group['id'],img)
        assert not any(c['parent_id']==leaf['id'] for c in cats),leaf['id']
        leaf['nativeParts']=True;leaf['direct_active_products']+=1
        specs={k:safe(d.get(k)) for k in ('Technical Specifications','Dimensions','Voltage','Wattage','Product Type') if safe(d.get(k))}
        # Avoid uncorroborated extracted fitment/spec claims. Keep descriptions and product identity.
        fit={}
        if kind=='covers':
            specs={k:v for k,v in specs.items() if k=='Product Type'}
        else:
            specs={k:v for k,v in specs.items() if k=='Product Type'}
        new.append({'publicSku':sku,'category':category,'subcategory':sub,'categoryId':leaf['id'],'title':title,'description':desc,'brand':safe(d.get('Brand')),'specifications':specs,'fitment':fit,'imageUrl':img,'priceDisplay':PRICE,'availabilityDisplay':'Availability to confirm','warranty':'Product specific warranty'})
        counts[category]+=1;jobs.append((img,raw))
    assert bookseen==set(refs) and used=={n for n in members if n.endswith('.png')}
    wb.close()
assert len(seen)==296 and len(new)+len(held)==296 and all(counts[x]>0 for x in ('Ignition Coils','Seat Covers','Steering Wheel Covers')),counts
def convert(job):
    n,b=job;dest=out/n;assert not dest.exists()
    dest.parent.mkdir(parents=True,exist_ok=True)
    with Image.open(io.BytesIO(b)) as im:im.save(dest,'WEBP',quality=88,method=4)
    with Image.open(dest) as im:
        assert im.size==(800,800);im.verify()
with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(convert,jobs))
rows.extend(new);total=len(rows)+619;assert len({p['publicSku'] for p in rows})==len(rows) and sum(c['direct_active_products'] for c in cats)==total
data['records']=sorted(rows,key=lambda p:p['publicSku']);payload.write_text(json.dumps(data,ensure_ascii=False));tp.write_text(json.dumps(tax,ensure_ascii=False))
marker.update(commit=os.environ['GITHUB_SHA'],baseline_commit=m['commit'])
marker['new_parts'].update(review_records=len(rows),total_native_products=total,catalogue_sha256=sha(payload.read_bytes()),categories=dict(Counter(p['category'] for p in rows)))
marker['covers_coils_intake']={'counts':dict(counts),'added':len(new),'source_commit':cfg['source']}
(out/'qa-build-result.json').write_text(json.dumps(marker))
changed={'assets/new-parts-review.json','assets/category-tree.json','qa-build-result.json','.htaccess'}
for n,digest in m['files'].items():
    if n not in changed:assert sha((out/n).read_bytes())==digest,n
Path('covers-coils-audit.json').write_text(json.dumps({'counts':dict(counts),'added':len(new),'asc':len(rows),'audio':619,'total':total,'held':held},indent=2))
print('COVERS_COILS_INTAKE_PASS',dict(counts),'TOTAL',total,flush=True)
