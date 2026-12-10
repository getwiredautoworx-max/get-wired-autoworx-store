"""Incremental ASC build from the exact verified 1780-product release; no partial sets."""
import io,json,zipfile,hashlib,re,os
from pathlib import Path
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from openpyxl import load_workbook
from PIL import Image
from reconcile_asc_helpers import clean,slug,sha,STOP,PRICE,replace
C=json.loads(Path('asc-expansion-source.json').read_text())
root=Path('source/suppliers/ASC')
actual={p.name for p in root.glob('*.zip')}
assert actual==set(C['files']) and len({x['sha'] for x in C['files'].values()})==len(actual)==29
for n,pin in C['files'].items():
    raw=(root/n).read_bytes()
    assert len(raw)==pin['size'] and hashlib.sha1(('blob %d\0'%len(raw)).encode()+raw).hexdigest()==pin['sha'],n
# Baseline provenance: pinned run and manifest hash of inner archive, previously hosted exact verification.
p=Path('baseline/Get-Wired-AutoWorx-Axxess-full-store.zip')
manifest=json.loads(Path('baseline/release-manifest.json').read_text())
assert manifest['commit']==C['baseline']['commit'] and manifest['products']==1780 and manifest['asc']==1161 and manifest['audio']==619
assert sha(p.read_bytes())==manifest['zip_sha256']
out=Path('stocked-preview');out.mkdir()
with zipfile.ZipFile(p) as z:
    assert z.testzip() is None and set(z.namelist())==set(manifest['files'])
    for n in z.namelist():
        q=Path(n);assert not q.is_absolute() and '..' not in q.parts and '\\' not in n
        raw=z.read(n);assert sha(raw)==manifest['files'][n]
        if n in ('.htaccess','robots.txt'):continue
        assert not any(x.startswith('.') for x in q.parts)
        f=out/q;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(raw)
payload=out/'assets/new-parts-review.json';data=json.loads(payload.read_text());rows=data['records'];assert len(rows)==1161
marker=json.loads((out/'qa-build-result.json').read_text());assert marker['commit']==C['baseline']['commit'] and marker['preview_only']
assert sha(payload.read_bytes())==marker['new_parts']['catalogue_sha256']
base_skus={p['publicSku'] for p in rows}
assert len(base_skus)==1161
# Read exact existing source mappings and all new source mappings; allow only documented aliases.
all_skus=set();all_codes={};overlaps={};books={}
for n in sorted(actual-set(C['incomplete'])):
    with zipfile.ZipFile(root/n) as z:
        assert z.testzip() is None
        for f in z.namelist():
            if f.endswith('.xlsx'):
                assert n not in books
                books[n]=z.read(f)
# The old and new sources are processed in canonical order so existing identities win.
old=[n for n in books if not any(g['match'] in n for g in C['groups'])]
new=[n for g in C['groups'] for n in books if g['match'] in n]
assert len(old)==8 and len(new)==5
for n in old+new:
    wb=load_workbook(io.BytesIO(books[n]),read_only=True,data_only=True)
    for v in wb['SKU Cross-Reference'].values:
        s=clean(v[0])
        if not re.fullmatch(r'GW[A-Z]+-\d{3}',s):continue
        code=clean(v[1]).casefold();assert code and s not in all_skus
        all_skus.add(s)
        if code in all_codes:
            overlaps[s]=all_codes[code]
        else:all_codes[code]=s
    wb.close()
assert len(all_skus)==2338 and overlaps==C['overlaps'] and len(all_codes)==2325
assert base_skus<=all_skus
policy=json.loads(Path('source/catalogue-policies/asc-marine-trailer-towing.json').read_text())['skuMapping'];assert len(policy)==377
treepath=out/'assets/category-tree.json';tree=json.loads(treepath.read_text());cats=tree['categories'];by={c['id']:c for c in cats}
def node(cid,name,parent,art=None):
    if cid not in by:
        c={'id':cid,'name':name,'parent_id':parent,'active':True,'sort_order':50,'slug':slug(name),'direct_active_products':0};cats.append(c);by[cid]=c
    c=by[cid];assert c['parent_id']==parent
    c.update(name=name,active=True)
    if art and not c.get('imageUrl'):c['imageUrl']=art
    return c
CARE='f98e7589-20a0-4825-9707-2680d29e5cb6'
EXT='9bbc3d8e-5c54-4a36-839d-7658a681ac31'
assert EXT in by and by[EXT]['parent_id']==CARE
roots={'Marine':'owner-marine','Trailer & Towing':'owner-trailer-towing'}
BODY='owner-body-exterior-spares'
held={};counts=Counter();corrected=[];jobs=[];new_skus=set();image_seen={};new_rows=[]
pack_ocr={'IL':'1L','SL':'5L','SOOML':'500ML','7S50ML':'750ML','1S5OML':'150ML','7S5ML':'75ML','7T50ML':'750ML','SO0OML':'500ML','S0OML':'500ML','1IL':'1L'}
ocr_pattern=re.compile(r'(?<![A-Za-z0-9])(?:'+ '|'.join(sorted(map(re.escape,pack_ocr),key=len,reverse=True))+r')(?![A-Za-z0-9])',re.I)
for g in C['groups']:
    names=sorted(n for n in actual if g['match'] in n);assert len(names)==g['parts']
    members={}
    for n in names:
        with zipfile.ZipFile(root/n) as z:
            for f in z.infolist():
                if f.is_dir():continue
                q=Path(f.filename);assert not q.is_absolute() and '..' not in q.parts and '\\' not in f.filename
                if q.suffix.lower()=='.txt':continue
                assert q.suffix.lower() in ('.xlsx','.png') and f.filename not in members and f.file_size<20_000_000
                members[f.filename]=z.read(f)
    workbook=[n for n in members if n.endswith('.xlsx')];assert len(workbook)==1
    folder=workbook[0].split('/')[0];wb=load_workbook(io.BytesIO(members[workbook[0]]),read_only=True,data_only=True)
    vals=list(wb['Store Upload'].values)
    cross={clean(v[0]):v for v in wb['SKU Cross-Reference'].values if re.fullmatch(r'GW[A-Z]+-\d{3}',clean(v[0]))}
    qa=defaultdict(set)
    for q in wb['Quality Assurance'].values:
        if clean(q[0]) in cross:qa[clean(q[0])].add(clean(q[2]))
    used=set();seen=set()
    for values in vals[3:]:
        if not values[0]:continue
        d=dict(zip(vals[2],values));sku=clean(d['Get Wired SKU']);assert sku not in seen and sku not in base_skus
        seen.add(sku)
        code=clean(cross[sku][1]);assert d['Selling Price'] is None and d['Stock Quantity'] is None and d['Price Display']==PRICE and d['Availability Status']=='Confirmation Required'
        path=folder+'/'+clean(d['Image Path']) if d['Image Path'] else None
        raw=None
        if path:
            assert path==folder+'/Images/'+sku+'.png' and path in members and path not in used;used.add(path);raw=members[path]
            with Image.open(io.BytesIO(raw)) as im:
                assert im.mode=='RGBA' and im.size==(800,800);im.verify()
            with Image.open(io.BytesIO(raw)) as im:
                lo,hi=im.getchannel('A').getextrema();assert lo==0 and hi>0
            dig=sha(raw)
            if dig in image_seen:
                assert {sku,image_seen[dig]}=={'GWWC-081','GWWC-106'},'Unexpected duplicate image '+sku
            image_seen[dig]=sku
        reason=None
        if not raw:reason='Missing image'
        elif any(STOP.search(clean(v)) for v in list(values)+list(cross[sku][2:])):reason='Discontinued'
        elif sku in overlaps:reason='Existing canonical product'
        elif sku.startswith('GWWC-'):
            if sku in {'GWWC-081','GWWC-106'}:reason='Shared photo applicability'
            elif qa[sku]-{'Identical Description for Distinct SKUs'}:reason='Source image review'
            elif d['Verification Status']!='Verified' and not qa[sku]:reason='Unspecified review'
        elif sku.startswith('GWPC-'):
            if qa[sku]-{'Identical Description for Distinct SKUs'}:reason='Source review required'
            elif d['Verification Status']!='Verified' and not qa[sku]:reason='Unspecified review'
        elif sku.startswith('GWMR-'):
            if sku in {'GWMR-088','GWMR-089'} and re.search(r'2015\s*[-–]\s*2017',clean(d['Product Description'])):pass
            elif d['Verification Status']!='Verified':reason='Source review required'
        elif d['Verification Status']!='Verified':reason='Source review required'
        if sku in {'GWLC-066','GWLC-067'}:reason='Battery acid handling and SDS'
        if sku in {'GWPC-042','GWPC-089','GWPC-090','GWMR-068'}:reason='Critical dimension or unusable image review'
        if sku=='GWMT-174':reason='Unverified lock dimension'
        if sku in {'GWLC-021','GWMT-198','GWMT-311','GWMT-312'}:reason='Conflicting or malformed critical rating'
        if sku.startswith('GWLC-') and not reason:
            # Repair only OCR tokens corroborated by an unambiguous correct capacity elsewhere
            # in the same source row; otherwise withhold, never guess a package capacity.
            keys=['Product Name','Product Description','Technical Specifications','Dimensions']
            corpus=' '.join(clean(d.get(k)) for k in keys)+ ' '+clean(cross[sku][2])
            matches=list(ocr_pattern.finditer(corpus))
            for match in matches:
                target=pack_ocr[match.group().upper()]
                pattern=r'(?<![A-Za-z0-9])'+re.escape(target)+r'(?:T)?(?![A-Za-z0-9])'
                if not re.search(pattern,corpus,re.I):reason='Uncorroborated capacity OCR';break
            if not reason and matches:
                for k in keys:
                    if d.get(k):d[k]=ocr_pattern.sub(lambda m:pack_ocr[m.group().upper()],str(d[k]))
                corrected.append(sku)
        if reason:held[sku]=reason;continue
        def safe(v):
            v=clean(v)
            v=re.sub(r'(?<!\w)'+re.escape(code)+r'(?!\w)','',v,flags=re.I)
            v=re.sub(r'Accessories Spares Centre(?: \(Pty\) Ltd)?','',v,flags=re.I)
            return re.sub(r'\s+',' ',v).strip(' ,;')
        title=safe(d['Product Name']);desc=safe(d['Product Description']);sub=safe(d['Subcategory'])
        assert title and desc and sub
        if sku in {'GWMT-001','GWMT-002'}:
            title=title[title.upper().index('FOLDING ANCHOR'):]
            desc=desc[desc.upper().index('FOLDING ANCHOR'):]
        rel='assets/new-parts/'+sku+'.webp'
        if sku.startswith('GWWC-'):
            category='Wheel Covers';cid='owner-wheel-covers';parent=EXT
            node(EXT,'Exterior Accessories',CARE,rel)['nativeBranch']=True
            title=sub.split(' Wheel Covers')[0]+' '+title
        elif sku.startswith('GWLC-'):
            category='Lubricants, Chemicals & Cleaning Equipment';cid='owner-lubricants-cleaning';parent=CARE
        elif sku.startswith('GWMR-'):
            category='Mirrors';cid='owner-mirrors';parent=BODY;node(BODY,'Body & Exterior Spares',None,rel)['nativeBranch']=True
        elif sku.startswith('GWPC-'):
            category='Automotive Panel Clips';cid='owner-panel-clips';parent=BODY;node(BODY,'Body & Exterior Spares',None,rel)['nativeBranch']=True
        else:
            m=policy[sku];assert m['subcategory']==sub
            category=m['department'];cid=m['departmentId'];parent=None;assert roots[category]==cid
        node(cid,category,parent,rel)['nativeBranch']=True
        leaf=cid+'-'+slug(sub)
        c=node(leaf,sub,cid,rel);c['nativeParts']=True;c['direct_active_products']+=1
        specs={k:safe(d.get(k)) for k in ('Technical Specifications','Dimensions','Voltage','Wattage','Product Type') if safe(d.get(k))}
        fit={k:safe(d.get(k)) for k in ('Vehicle Make','Vehicle Model','Vehicle Year Range','Engine Compatibility') if safe(d.get(k))}
        if sku.startswith('GWPC-'):
            # Panel-clip dimensions and pack counts must not be presented as engines or wattage.
            fit.pop('Engine Compatibility',None);specs.pop('Wattage',None)
        if sku=='GWMR-128':fit.pop('Engine Compatibility',None)
        new_rows.append({'publicSku':sku,'category':category,'subcategory':sub,'categoryId':leaf,'title':title,'description':desc,'brand':safe(d['Brand']),'specifications':specs,'fitment':fit,'imageUrl':rel,'priceDisplay':PRICE,'availabilityDisplay':'Availability to confirm','warranty':'Product specific warranty'})
        new_skus.add(sku);counts[category]+=1;jobs.append((rel,raw))
    assert seen==set(cross) and len(seen)==g['source'] and used=={n for n in members if n.endswith('.png')}
    wb.close()
assert len(new_rows)+len(held)==1081 and len(new_skus)==len(new_rows) and counts['Wheel Covers']==85
assert all(k in held for k in overlaps)
def convert(job):
    rel,raw=job;dest=out/rel;dest.parent.mkdir(parents=True,exist_ok=True)
    with Image.open(io.BytesIO(raw)) as im:im.save(dest,'WEBP',quality=88,method=4)
    with Image.open(dest) as im:assert im.size==(800,800);im.verify()
with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(convert,jobs))
rows.extend(new_rows)
total=len(rows)+619;assert len({p['publicSku'] for p in rows})==len(rows)
assert sum(c['direct_active_products'] for c in cats)==total
assert all((out/p['imageUrl']).is_file() for p in rows)
data['records']=sorted(rows,key=lambda p:p['publicSku']);payload.write_text(json.dumps(data,ensure_ascii=False))
treepath.write_text(json.dumps(tree,ensure_ascii=False))
f=out/'index-new.html';h=f.read_text()
h=replace(h,"'owner-workshop-tools'];","'owner-workshop-tools','owner-marine','owner-trailer-towing','owner-body-exterior-spares'];");f.write_text(h)
f=out/'preview-category.html';h=f.read_text()
h=replace(h,"['Workshop Tools & Equipment','owner-workshop-tools']];","['Workshop Tools & Equipment','owner-workshop-tools'],['Marine','owner-marine'],['Trailer & Towing','owner-trailer-towing'],['Body & Exterior Spares','owner-body-exterior-spares']];");f.write_text(h)
marker['commit']=os.environ['GITHUB_SHA']
marker['new_parts']={'source_records':2338,'review_records':len(rows),'withheld':2338-len(rows),'categories':dict(Counter(p['category'] for p in rows)),'total_native_products':total,'catalogue_sha256':sha(payload.read_bytes())}
(out/'qa-build-result.json').write_text(json.dumps(marker))
summary={'source_archives':29,'complete_groups':13,'new_source':1081,'new_retained':len(new_rows),'new_withheld':len(held),'new_counts':dict(counts),'reasons':dict(Counter(held.values())),'corroborated_ocr_repairs':len(corrected),'total':total,'asc':len(rows),'audio':619,'incomplete_groups':[]}
print('ASC_EXPANSION_RESULT',json.dumps(summary),flush=True)
Path('expansion-audit.json').write_text(json.dumps({**summary,'withheld_skus':held,'corrected_skus':corrected},indent=2))
