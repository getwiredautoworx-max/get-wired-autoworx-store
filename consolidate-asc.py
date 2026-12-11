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
P=Path('source/catalogue-policies')
p1=json.loads((P/'asc-trailer-viscous-w10-intake.json').read_text())
p2=json.loads((P/'asc-d9-coils-renault-suzuki-intake.json').read_text())
routes={p['publicSku']:p for p in json.loads(Path('candidate-routes.json').read_text())['products']}
groups={**p1['stats'],**{k:v for k,v in p2['stats'].items() if k!='Ignition_Coils_Special'}}
expected={sku for g in groups.values() for sku in g['candidateSkuAllowlist']}
assert len(expected)==386
selected={k:[p for p in cfg['archives'] if p['sha'] in {v['gitBlob'] for v in g['packages']}] for k,g in groups.items()}
for k,g in groups.items():assert {(p['sha'],p['size']) for p in selected[k]}=={(v['gitBlob'],v['bytes']) for v in g['packages']}
identities={};bycode=defaultdict(set);stage=[]
for pin in cfg['archives']:
    with archive(pin) as z:
        for n in z.namelist():
            pathcheck(n)
            if not n.lower().endswith('.xlsx'):continue
            wb=load_workbook(io.BytesIO(z.read(n)),read_only=True,data_only=True)
            refs=cross(wb)
            assert refs,n
            for sku,code in refs.items():
                assert code and sku not in identities,sku
                identities[sku]=code.casefold();bycode[code.casefold()].add(sku)
            if 'Regulators_Store_Upload' in n or 'Stainless_And_Galvanised_Store_Upload' in n:
                vals=list(wb['Store Upload'].values)
                for v in vals[3:]:
                    if not v[0]:continue
                    d=dict(zip(vals[2],v));sku=clean(d['Get Wired SKU'])
                    if sku not in refs:continue
                    stage.append({'sku':sku,'source_group':'Regulators' if sku.startswith('GWRG-') else 'Stainless & Galvanised','source_status':clean(d.get('Verification Status')),'source_category':clean(d.get('Category')),'source_subcategory':clean(d.get('Subcategory')),'has_image':bool(d.get('Image Path'))})
            wb.close()
assert len(identities)==4115,len(identities)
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
assert not expected.intersection(old)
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
PRICE='Price On Request due to Limited Stock and Availability'
holds={};counts=Counter();new=[];jobs=[];seen=set();hashes=set();newcodes=set();collections=defaultdict(list)
def route(kind,sku,d,sub):
    if kind=='Trailer_And_Towing':return ['Trailer & Towing',sub]
    if kind=='W10_Windshields':return ['Car Care & Accessories','Exterior Accessories','Window Wind Deflectors (W10 Range)',sub]
    if kind=='Viscous_Units_And_Fan_Blades':
        # Do not classify from the broad catalogue heading, which contains every product type.
        fields=[clean(d.get(k)).lower() for k in ('Product Type','Product Name','Subcategory')]
        cat=None
        for s in fields:
            hits=set()
            if re.search(r'\b(?:viscous|fan clutch)\b',s):hits.add('Viscous Fan Clutches')
            if re.search(r'\b(?:electric|motor|radiator fan assembly)\b',s):hits.add('Electric Radiator Fans & Motors')
            if re.search(r'\b(?:fan blades?|fan blades? only)\b',s):hits.add('Fan Blades')
            if len(hits)==1:cat=hits.pop();break
            if len(hits)>1:break
        if not cat:return None
        return ['Engine Spares',cat,sub]
    r=routes[sku]
    path=[r['department'],r['category']]
    if r.get('subcategory'):path.append(r['subcategory'])
    elif kind=='D9_Dress_Up_Kits':path.append(sub)
    # Avoid duplicated category labels and keep source make grouping where the route is exact.
    return [v for i,v in enumerate(path) if i==0 or v.casefold()!=path[i-1].casefold()]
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
    refs=cross(wb);vals=list(wb['Store Upload'].values);bookseen=set();used=set()
    allow=set(groups[kind]['candidateSkuAllowlist'])
    assert len(refs)==groups[kind]['source']
    for v in vals[3:]:
        if not v[0]:continue
        d=dict(zip(vals[2],v));sku=clean(d['Get Wired SKU']);code=refs[sku];norm=code.casefold()
        assert sku not in bookseen and identities[sku]==norm
        bookseen.add(sku)
        if sku not in allow:continue
        assert sku not in seen and sku not in old;seen.add(sku)
        if len(bycode[norm])>1 or norm in newcodes:holds[sku]='Canonical identity overlap';continue
        if not (d['Selling Price'] is None and d['Stock Quantity'] is None and d['Price Display']==PRICE and d['Availability Status']=='Confirmation Required'):holds[sku]='Unexpected price or stock';continue
        if re.search(r'\b(?:discontinu(?:ed|ation)|discon|obsolete)\b',' '.join(clean(x) for x in v),re.I):holds[sku]='Discontinued';continue
        n=folder+'/'+clean(d['Image Path'])
        if n!=folder+'/Images/'+sku+'.png' or n not in members or n in used:holds[sku]='Missing or incorrect image';continue
        raw=members[n];used.add(n)
        try:
            with Image.open(io.BytesIO(raw)) as im:
                assert im.mode=='RGBA' and im.size==(800,800);im.verify()
            with Image.open(io.BytesIO(raw)) as im:
                lo,hi=im.getchannel('A').getextrema();assert lo==0 and hi>0
        except Exception:holds[sku]='Image verification failed';continue
        def safe(v):
            v=clean(v)
            v=re.sub(r'(?<!\w)'+re.escape(code)+r'(?!\w)','',v,flags=re.I)
            v=re.sub(r'Accessories Spares Centre(?: \(Pty\) Ltd)?','',v,flags=re.I)
            return re.sub(r'\s+',' ',v).strip(' ,;')
        title=safe(d['Product Name']);desc=safe(d['Product Description']);sub=safe(d['Subcategory'])
        if not title or not desc or not sub:holds[sku]='Incomplete identity';continue
        corrections=p1.get('metadataCorrections',{}).get(sku,{})
        if corrections.get('verifyVehicleSpelling') or corrections.get('removeExtraneousLeadingOCR'):holds[sku]='Unresolved source text correction';continue
        if corrections.get('removeLeadingOCR'):
            lead=corrections['removeLeadingOCR']
            title=re.sub('^'+re.escape(lead),'',title,flags=re.I);desc=re.sub('^'+re.escape(lead),'',desc,flags=re.I)
        if corrections.get('yearRange'):
            # Avoid displaying conflicting extracted years in structured fitment.
            if not re.search(r'\d{4}\s*[-–]\s*\d{4}',title+' '+desc):holds[sku]='Year correction needs source corroboration';continue
            title=re.sub(r'\d{4}\s*[-–]\s*\d{4}',corrections['yearRange'],title)
            desc=re.sub(r'\d{4}\s*[-–]\s*\d{4}',corrections['yearRange'],desc)
        path=route(kind,sku,d,sub)
        if not path:holds[sku]='Unresolved product type';continue
        digest=sha(raw)
        if digest in hashes:holds[sku]='Duplicate selected image';continue
        hashes.add(digest);newcodes.add(norm)
        img='assets/new-parts/'+sku+'.webp'
        category=leaf_for(path,img)
        category['direct_active_products']+=1
        spec={}
        if corrections.get('dimensionFromDescription'):spec['Dimensions']=corrections['dimensionFromDescription']
        if corrections.get('wattage'):spec['Wattage']=corrections['wattage']
        col=routes.get(sku,{}).get('sourceCollection')
        if col:collections[col].append(sku);spec['Catalogue collection']=col
        # Source collection is NOT fitment. No uncorroborated structured compatibility claims.
        new.append({'publicSku':sku,'category':path[1],'subcategory':sub,'categoryId':category['id'],'title':title,'description':desc,'brand':safe(d.get('Brand')),'specifications':spec,'fitment':{},'imageUrl':img,'priceDisplay':PRICE,'availabilityDisplay':'Availability to confirm','warranty':'Product specific warranty'})
        counts[kind]+=1;jobs.append((img,raw))
    assert bookseen==set(refs)
    wb.close()
assert seen==expected and len(new)+len(holds)==386
assert all(counts[g]>0 for g in groups),counts
# Explicitly stage, rather than release, the two remaining non-allowlisted source groups.
for item in stage:
    sku=item['sku'];reasons=[]
    if len(bycode[identities[sku]])>1:reasons.append('Canonical identity overlap')
    if item['source_status']!='Verified':reasons.append('Source review flag')
    if not item['has_image']:reasons.append('Missing image reference')
    if sku in {'GWRG-081','GWRG-082','GWRG-138','GWRG-139','GWRG-152','GWRG-153','GWRG-154','GWRG-155','GWSG-077','GWSG-078','GWSG-081','GWSG-119','GWSG-150','GWSG-151','GWSG-361','GWSG-363','GWSG-366','GWSG-368','GWSG-374'}:reasons.append('Existing safety/image/discontinuation hold')
    item['hold_reasons']=reasons or ['Exact eligibility and technical/image review not closed']
assert len(stage)==540,len(stage)
def convert(job):
    n,b=job;dest=out/n;assert not dest.exists()
    dest.parent.mkdir(parents=True,exist_ok=True)
    with Image.open(io.BytesIO(b)) as im:im.save(dest,'WEBP',quality=88,method=4)
    with Image.open(dest) as im:assert im.size==(800,800);im.verify()
with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(convert,jobs))
rows.extend(new);total=len(rows)+619
assert len({p['publicSku'] for p in rows})==len(rows) and sum(c['direct_active_products'] for c in cats)==total
assert all((out/p['imageUrl']).is_file() and p['priceDisplay']==PRICE for p in rows)
assert all(old[p['publicSku']]==p for p in rows if p['publicSku'] in old)
data['records']=sorted(rows,key=lambda p:p['publicSku']);payload.write_text(json.dumps(data,ensure_ascii=False));tp.write_text(json.dumps(tax,ensure_ascii=False))
# Dynamic homepage/category navigation: the original fixed IDs are ordering preferences, not visibility filters.
f=out/'index-new.html';h=f.read_text()
# Replace the historical chosen statement within renderCats, preserving any separate audio tile.
begin=h.index('function renderCats(){')
stop=h.index('let currentShopList=',begin)
block=h[begin:stop]
selection=re.compile(r'(\bconst\s+chosen\s*=\s*)HOME_CATEGORY_IDS\.map\([^;]+;')
matches=list(selection.finditer(block))
assert len(matches)==1,('Unexpected renderCats selection',block[:1800])
old_selection=matches[0].group(0)
print('HOMEPAGE_SELECTION_SOURCE',old_selection,flush=True)
audio_excluded=bool(re.search(r'c\.id\s*!==?\s*audioId|audioId\s*!==?\s*c\.id',old_selection))
audio_guard='&&c.id!==audioId' if audio_excluded else ''
expression="categories.filter(c=>c.parent_id==null&&c.active&&categoryProductCount(c.id)>0"+audio_guard+").sort((a,b)=>{const rank=c=>HOME_CATEGORY_IDS.includes(c.id)?HOME_CATEGORY_IDS.indexOf(c.id):HOME_CATEGORY_IDS.length;return rank(a)-rank(b)||(Number(a.sort_order)||0)-(Number(b.sort_order)||0)||a.name.localeCompare(b.name)})"
block=selection.sub(lambda m:m.group(1)+expression+';',block,count=1)
h=h[:begin]+block+h[stop:]
anchor='if(HOME_CATEGORY_IDS.includes(c.id))return'
if h.count(anchor)==1:
    h=h.replace(anchor,'if(c.parent_id==null&&c.active)return',1)
else:
    assert 'if(c.parent_id==null&&c.active)return' in h,('Unexpected catNode root renderer',h[h.index('function catNode'):h.index('function catNode')+1800])
f.write_text(h)
f=out/'preview-category.html';h=f.read_text()
anchor='const roots=ROOTS.map(([label,cid])=>{const c=byId.get(cid);return c?{...c,label,count:total(c)}:null}).filter(c=>c&&c.count>0);'
assert h.count(anchor)==1
h=h.replace(anchor,"const rank=c=>{const n=ROOTS.findIndex(([,id])=>id===c.id);return n<0?ROOTS.length:n};const roots=cats.filter(c=>c.parent_id==null&&total(c)>0).sort((a,b)=>rank(a)-rank(b)||(Number(a.sort_order)||0)-(Number(b.sort_order)||0)||a.name.localeCompare(b.name)).map(c=>({...c,label:ROOTS.find(([,id])=>id===c.id)?.[0]||c.name,count:total(c)}));")
f.write_text(h)
marker.update(commit=os.environ['GITHUB_SHA'],baseline_commit=m['commit'])
marker['new_parts'].update(review_records=len(rows),total_native_products=total,catalogue_sha256=sha(payload.read_bytes()),categories=dict(Counter(p['category'] for p in rows)))
marker['consolidated_intake']={'counts':dict(counts),'added':len(new),'held':len(holds),'automatic_navigation':True}
(out/'qa-build-result.json').write_text(json.dumps(marker))
changed={'assets/new-parts-review.json','assets/category-tree.json','qa-build-result.json','index-new.html','preview-category.html','.htaccess'}
for n,digest in m['files'].items():
    if n not in changed:assert sha((out/n).read_bytes())==digest,n
Path('consolidated-intake-audit.json').write_text(json.dumps({'counts':dict(counts),'added':len(new),'asc':len(rows),'audio':619,'total':total,'holds':holds,'collections':dict(collections),'staged_not_published':stage},indent=2))
print('CONSOLIDATED_INTAKE_PASS',dict(counts),'TOTAL',total,'HELD',len(holds),'STAGED',len(stage),flush=True)
