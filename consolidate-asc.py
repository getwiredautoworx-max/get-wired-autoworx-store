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
cfg=json.loads(Path('consolidated-asc-pins.json').read_text())
identities={};bycode=defaultdict(set);inventory=[];workbook_notes=[]
for pin in cfg['archives']:
    with archive(pin) as z:
        for n in z.namelist():
            pathcheck(n)
            if not n.lower().endswith('.xlsx'):continue
            wb=load_workbook(io.BytesIO(z.read(n)),read_only=True,data_only=True)
            refs=cross(wb);wb.close()
            assert refs,('No SKU rows in workbook',pin['path'],n)
            for sku,code in refs.items():
                assert code and sku not in identities,('Duplicate source SKU',sku)
                identities[sku]=code.casefold();bycode[code.casefold()].add(sku)
            inventory.append((Path(n).stem,set(refs)))
# Restore exact package and preserve previous catalogue and policies.
base=Path('baseline');m=json.loads((base/'release-manifest.json').read_text());arc=base/'Get-Wired-AutoWorx-Axxess-full-store.zip'
assert m['commit']=='d0541118fffc3ba1010200f83c2ba64dbc7c77e1' and m['products']==3146 and m['asc']==2527 and m['audio']==619 and m['preview_only']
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
assert len(old)==len(rows)==2527 and set(old)<=set(identities)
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

PRICE='Price On Request due to Limited Stock and Availability'
# A disputed prior dimension must not be represented as verified.
p=old.get('GWMT-203')
if p:
    for k in ('title','description'):
        p[k]=re.sub(r'(?<!\d)(?:1450|150)\s*[x×]\s*80\s*(?:mm)?','',p[k],flags=re.I).strip(' ,;')
    p['specifications']={k:v for k,v in p.get('specifications',{}).items() if k not in ('Dimensions','Technical Specifications')}
    p['description']+=' Confirm exact dimensions before ordering.'
# Reuse existing department and category IDs; never duplicate a sibling by name.
def root(name,img):
    c=node('owner-'+slug(name),name,None,img)
    assert not c.get('nativeParts'),name
    return c
def leaf_for(dept,labels,img):
    parent=root(dept,img)
    for i,name in enumerate(labels):
        if not name:continue
        c=node(parent['id']+'-'+slug(name),name,parent['id'],img)
        if i<len(labels)-1:
            # Existing direct products may coexist with children; expose them using a native link below.
            if c.get('direct_active_products',0)>0:
                direct=node(c['id']+'-all-items','Other '+name,c['id'],img)
                for row in rows:
                    if row['categoryId']==c['id']:row['categoryId']=direct['id']
                direct['direct_active_products']+=c['direct_active_products'];direct['nativeParts']=True
                c['direct_active_products']=0;c.pop('nativeParts',None)
            c['nativeBranch']=True
        parent=c
    assert not any(x['parent_id']==parent['id'] for x in cats),('Leaf has children',parent['name'])
    parent['nativeParts']=True;return parent
def strip_private(v,code):
    v=clean(v)
    v=re.sub(r'(?<!\w)'+re.escape(code)+r'(?!\w)','',v,flags=re.I)
    v=re.sub(r'Accessories Spares Centre(?: \(Pty\) Ltd)?','',v,flags=re.I)
    return re.sub(r'\s+',' ',v).strip(' ,;')
held={};counts=Counter();new=[];jobs=[];seen=set();newcodes=set();hashes=set()
hardware_holds={77,78,81,119,150,151,361,363,366,368,374}
for g in cfg['groups']:
    kind=g['name'];allow=set(g.get('allow',[]));members={}
    for pin in g['archives']:
        with archive(pin) as z:
            assert z.testzip() is None
            for f in z.infolist():
                if f.is_dir():continue
                p=pathcheck(f.filename)
                if p.suffix.lower()=='.txt':continue
                assert p.suffix.lower() in ('.xlsx','.png') and f.filename not in members and f.file_size<20_000_000
                members[f.filename]=z.read(f)
    books=[n for n in members if n.endswith('.xlsx')];assert len(books)==1,kind
    book=books[0];folder=book.split('/')[0];wb=load_workbook(io.BytesIO(members[book]),read_only=True,data_only=True)
    refs=cross(wb);vals=list(wb['Store Upload'].values);bookseen=set();used=set()
    assert len(refs)==g['source'],(kind,len(refs))
    qa=defaultdict(set)
    for v in wb['Quality Assurance'].values:
        if clean(v[0]) in refs:qa[clean(v[0])].add(clean(v[2]))
    for v in vals[3:]:
        if not v[0]:continue
        d=dict(zip(vals[2],v));sku=clean(d['Get Wired SKU']);code=refs[sku];norm=code.casefold()
        assert sku not in seen and sku not in old and identities[sku]==norm,sku
        seen.add(sku);bookseen.add(sku)
        assert d['Selling Price'] is None and d['Stock Quantity'] is None and d['Price Display']==PRICE and d['Availability Status']=='Confirmation Required',sku
        title=strip_private(d.get('Product Name'),code);desc=strip_private(d.get('Product Description'),code);sub=strip_private(d.get('Subcategory'),code)
        corpus=' '.join(clean(x) for x in v)
        n=folder+'/'+clean(d.get('Image Path'));raw=members.get(n)
        if raw is not None:
            assert n==folder+'/Images/'+sku+'.png' and n not in used,sku
            used.add(n)
        reason=None;dept=None;labels=None
        if not raw or not title or not desc or not sub:reason='Missing usable image or identity'
        elif re.search(r'\b(?:discontinu(?:ed|ation)|discon(?:ti)?|obsolete|no longer available)\b',corpus,re.I):reason='Discontinued'
        elif len(bycode[norm])>1 or norm in newcodes:reason='Canonical identity overlap'
        elif 'allow' in g and sku not in allow:reason='Existing policy exclusion'
        elif kind=='Regulators':
            num=int(sku[-3:])
            if num in {81,82,138,139,152,153,154,155}:reason='Prior image or gas safety hold'
            elif qa[sku]-{'Identical Description for Distinct SKUs'} or (d['Verification Status']!='Verified' and not qa[sku]):reason='Unresolved source review'
            else:
                r=next((x for x in cfg['regRouting'] if x['sourceSubcategory']==sub),None)
                if not r or r.get('status'):reason='Unresolved category/safety'
                else:dept=r['department'];labels=[r['category']]
        elif kind=='Hardware':
            # No original PDF corroborating load ratings. Hold all load-bearing, towing,
            # rigging, safety-critical and ambiguous products; accept only clearly ordinary hardware.
            num=int(sku[-3:])
            if num in hardware_holds:reason='Prior hardware quality hold'
            elif qa[sku]-{'Identical Description for Distinct SKUs'} or (d['Verification Status']!='Verified' and not qa[sku]):reason='Unresolved source review'
            elif re.search(r'\b(?:load|capacity|breaking|rated|towing|tow|anchor|shackle|pulley|block|winch|chain|rope|wire\s+rope|rigging|lifting|hoist|hook|eye\s*bolt|turnbuckle|swage|thimble|cleat|carabiner|snap|safety|kg|kn|tonne)\b',title+' '+desc+' '+sub,re.I):reason='Safety/rating evidence required'
            elif not re.search(r'\b(?:hinge|hinges|handle|handles|latch|latches|clamp|clamps|bracket|brackets|washer|washers|screw|screws|nut|nuts|bolt|bolts|fastener|fasteners|plate|plates)\b',title+' '+sub,re.I):reason='Hardware type not independently confirmed'
            else:dept='Hardware & Fasteners';labels=[sub]
        elif sku in cfg['route']:
            r=cfg['route'][sku];dept=r['department'];labels=[r['category']]
            if r.get('subcategory'):labels.append(r['subcategory'])
            if sub.casefold() not in {x.casefold() for x in labels}:labels.append(sub)
        elif kind=='Trailer_And_Towing':
            dept='Trailer & Towing';labels=[sub]
        elif kind=='W10_Windshields':
            dept='Car Care & Accessories';labels=['Exterior Accessories','Window Wind Deflectors (W10 Range)',sub]
        elif kind=='Viscous_Units_And_Fan_Blades':
            dept='Engine Spares'
            if re.search(r'\bviscous\b',title+' '+sub,re.I):label='Viscous Fan Clutches'
            elif re.search(r'\b(?:electric|motor|radiator fan)\b',title+' '+sub,re.I):label='Electric Radiator Fans & Motors'
            elif re.search(r'\b(?:blade|blades)\b',title+' '+sub,re.I):label='Fan Blades'
            else:reason='Unresolved cooling product type';label=None
            labels=[label,sub] if label else []
        else:reason='No approved route'
        if reason:held[sku]=reason;continue
        try:
            with Image.open(io.BytesIO(raw)) as im:
                assert im.mode=='RGBA' and im.size==(800,800);im.verify()
            with Image.open(io.BytesIO(raw)) as im:
                lo,hi=im.getchannel('A').getextrema();assert lo==0 and hi>0
        except Exception:
            held[sku]='Invalid or unusable PNG';continue
        digest=sha(raw)
        if digest in hashes:held[sku]='Duplicate selected image';continue
        hashes.add(digest);newcodes.add(norm)
        # Retain only corroborated explicit metadata; don't copy unverified OCR fields.
        corr=cfg['corrections'].get(sku,{})
        if corr.get('removeLeadingOCR'):
            for bad in [corr['removeLeadingOCR']]:
                if title.lower().startswith(bad.lower()):title=title[len(bad):].strip()
                if desc.lower().startswith(bad.lower()):desc=desc[len(bad):].strip()
        if corr.get('removeExtraneousLeadingOCR'):
            held[sku]='Unresolved leading OCR correction';continue
        if corr.get('verifyVehicleSpelling'):
            held[sku]='Vehicle spelling requires source confirmation';continue
        fit={}
        if corr.get('yearRange'):fit['Vehicle Year Range']=corr['yearRange']
        specs={}
        if corr.get('dimensionFromDescription'):specs['Dimensions']=corr['dimensionFromDescription']
        if corr.get('wattage'):specs['Wattage']=corr['wattage']
        img='assets/new-parts/'+sku+'.webp'
        # Deduplicate adjacent category labels; source collection never implies fitment.
        labels=[x for i,x in enumerate(labels) if x and (i==0 or x.casefold()!=labels[i-1].casefold())]
        leaf=leaf_for(dept,labels,img)
        leaf['direct_active_products']+=1
        row={'publicSku':sku,'category':labels[0],'subcategory':sub,'categoryId':leaf['id'],'title':title,'description':desc,'brand':strip_private(d.get('Brand'),code),'specifications':specs,'fitment':fit,'imageUrl':img,'priceDisplay':PRICE,'availabilityDisplay':'Availability to confirm','warranty':'Product specific warranty'}
        new.append(row);counts[kind]+=1;jobs.append((img,raw))
    assert bookseen==set(refs),kind
    assert used=={n for n in members if n.endswith('.png')},('Unmapped images',kind)
    wb.close()
assert len(new)+len(held)==len(seen)
def convert(job):
    n,b=job;dest=out/n;assert not dest.exists()
    dest.parent.mkdir(parents=True,exist_ok=True)
    with Image.open(io.BytesIO(b)) as im:im.save(dest,'WEBP',quality=88,method=4)
    with Image.open(dest) as im:
        assert im.size==(800,800);im.verify()
with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(convert,jobs))
rows.extend(new);total=len(rows)+619
assert len({p['publicSku'] for p in rows})==len(rows) and set(old)<={p['publicSku'] for p in rows}
assert sum(c['direct_active_products'] for c in cats)==total
data['records']=sorted(rows,key=lambda p:p['publicSku']);payload.write_text(json.dumps(data,ensure_ascii=False));tp.write_text(json.dumps(tax,ensure_ascii=False))
# Replace inclusion allowlists with actual active populated roots. Original order is preference only.
f=out/'index-new.html';h=f.read_text()
match=re.search(r'const HOME_CATEGORY_IDS=(\[[^\n;]*\]);',h);assert match
h=h[:match.start()]+'const HOME_CATEGORY_ORDER='+match[1]+';function homeCategoryIds(){return categories.filter(c=>c.active&&c.parent_id==null&&categoryProductCount(c.id)>0).sort((a,b)=>{const rank=c=>{const i=HOME_CATEGORY_ORDER.indexOf(c.id);return i<0?1000+(Number(c.sort_order)||0):i};return rank(a)-rank(b)||a.name.localeCompare(b.name)}).map(c=>c.id)}'+h[match.end():]
h=h.replace('HOME_CATEGORY_IDS.includes(','homeCategoryIds().includes(').replace('HOME_CATEGORY_IDS.map(','homeCategoryIds().map(')
assert 'HOME_CATEGORY_IDS' not in h
f.write_text(h)
f=out/'preview-category.html';h=f.read_text()
h,n=re.subn(r'const ROOTS=\[[^\n;]*\];','',h,count=1);assert n==1
anchor="document.getElementById('grid').dataset.debug="
assert anchor in h
h=h.replace(anchor,"const ROOTS=cats.filter(c=>c.parent_id==null&&total(c)>0).map(c=>[c.name,c.id]);"+anchor,1)
f.write_text(h)
# Collections link to native product detail; not additional copies or fitment certification.
visible={p['publicSku'] for p in rows}
collections={name:[sku for sku in skus if sku in visible] for name,skus in cfg['collections'].items()}
(out/'assets/vehicle-collections.json').write_text(json.dumps({'notice':'Catalogue collection only — confirm exact vehicle fitment','collections':collections},ensure_ascii=False))
marker.update(commit=os.environ['GITHUB_SHA'],baseline_commit=m['commit'])
marker['new_parts'].update(review_records=len(rows),total_native_products=total,catalogue_sha256=sha(payload.read_bytes()),categories=dict(Counter(p['category'] for p in rows)))
marker['consolidated_intake']={'counts':dict(counts),'added':len(new),'held':len(held),'source_commit':cfg['source']}
(out/'qa-build-result.json').write_text(json.dumps(marker))
changed={'assets/new-parts-review.json','assets/category-tree.json','qa-build-result.json','index-new.html','preview-category.html','.htaccess'}
for n,digest in m['files'].items():
    if n not in changed:assert sha((out/n).read_bytes())==digest,n
source=[{'source':name,'rows':len(skus),'visible':len(skus&visible),'not_visible':len(skus-visible)} for name,skus in inventory]
assert visible<=set(identities)
Path('consolidated-audit.json').write_text(json.dumps({'counts':dict(counts),'added':len(new),'asc':len(rows),'audio':619,'total':total,'held':held,'source_coverage':source,'collections':{k:len(v) for k,v in collections.items()}},indent=2))
print('CONSOLIDATED_ASC_PASS',json.dumps({'counts':dict(counts),'added':len(new),'held':len(held),'total':total}),flush=True)
for s in source:print('SOURCE_COVERAGE',json.dumps(s),flush=True)
