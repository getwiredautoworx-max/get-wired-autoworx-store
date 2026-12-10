"""Pinned ASC intake; fail closed on duplicate archive/SKU, missing images or discontinued products."""
import hashlib,io,json,os,re,sys,zipfile
from pathlib import Path
from collections import Counter
from openpyxl import load_workbook
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
CFG=json.loads(Path(__file__).with_name('asc-reconciliation-source.json').read_text())
PRICE='Price On Request due to Limited Stock and Availability'
AUTO='ba263c9f-d038-48bd-bca0-944f3ebdc5e9'
CARE='f98e7589-20a0-4825-9707-2680d29e5cb6'
TOOLS='owner-workshop-tools'
MAP={
'Automotive Fuses & Circuit Protection':('2a3c2f37-19de-472c-8fe9-d6c61ee4fd16',AUTO),
'Automotive Switches':('owner-auto-switches',AUTO),
'Automotive Sensors':('owner-auto-sensors',AUTO),
'Car Mats':('c35d15c1-d665-413f-b528-878b6a655d5d',CARE),
'Specialised Automotive Tools':('owner-specialised-tools',TOOLS)}
STOP=re.compile(r'\b(?:discontinu(?:ed|ation)|production\s+(?:has\s+)?stopped|stopped\s+production|no\s+longer\s+(?:available|manufactured|produced)|obsolete|end[\s-]+of[\s-]+life)\b',re.I)
def sha(b):return hashlib.sha256(b).hexdigest()
def clean(v):return str(v).strip() if v is not None else ''
def slug(v):return re.sub(r'[^a-z0-9]+','-',v.lower()).strip('-')
def replace(s,a,b):
    assert a in s,('missing template anchor',a[:100])
    return s.replace(a,b,1)
def unpack(archive,out):
    raw=archive.read_bytes();assert sha(raw)==CFG['base']['zip_sha256']
    out.mkdir(exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None
        for m in z.infolist():
            p=Path(m.filename)
            assert not p.is_absolute() and '..' not in p.parts and '\\' not in m.filename
            if m.is_dir() or m.filename in ('.htaccess','robots.txt'):continue
            assert not any(x.startswith('.') for x in p.parts)
            dest=out/p;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(m))
    marker=json.loads((out/'qa-build-result.json').read_text())
    assert marker['commit']==CFG['base']['commit'] and marker['preview_only'] and marker['new_parts']['review_records']==354
    assert sha((out/'assets/new-parts-review.json').read_bytes())==marker['new_parts']['catalogue_sha256']
    assert sha((out/'catalogue.js').read_bytes())==marker['catalogue_sha256']
    return marker
def scan(root,out=None):
    actual={p.name for p in root.glob('*.zip')}
    assert actual==set(CFG['files']),('unexpected archive set',sorted(actual^set(CFG['files'])))
    assert len({f['sha'] for f in CFG['files'].values()})==len(actual)==15
    all_skus=set();all_codes=set();all_images=set();published=[];held={};counts={};jobs=[]
    base=json.loads((out/'assets/new-parts-review.json').read_text())['records'] if out else []
    base_by={p['publicSku']:p for p in base}
    if out:assert len(base_by)==354
    for category,cfg in CFG['groups'].items():
        members={}
        names=sorted(n for n in actual if cfg['match'] in n)
        assert names
        for name in names:
            raw=(root/name).read_bytes();pin=CFG['files'][name]
            assert len(raw)==pin['size'] and hashlib.sha1(('blob %d\0'%len(raw)).encode()+raw).hexdigest()==pin['sha'],name
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                assert z.testzip() is None
                for m in z.infolist():
                    if m.is_dir():continue
                    p=Path(m.filename)
                    assert not p.is_absolute() and '..' not in p.parts and '\\' not in m.filename
                    if p.suffix.lower()=='.txt':continue
                    assert p.suffix.lower() in ('.png','.xlsx') and m.filename not in members and m.file_size<20_000_000,m.filename
                    members[m.filename]=z.read(m)
        books=[n for n in members if n.endswith('.xlsx')];assert len(books)==1
        book=books[0];folder=book.split('/')[0]
        wb=load_workbook(io.BytesIO(members[book]),read_only=True,data_only=True)
        vals=list(wb['Store Upload'].values)
        cross={clean(v[0]):v for v in wb['SKU Cross-Reference'].values if re.fullmatch(r'GW[A-Z]+-\d{3}',clean(v[0]))}
        assert len(cross)==cfg['source'] and all(clean(v[1]) for v in cross.values())
        extra={cfg.get('prefix','')+'-%03d'%x for x in cfg.get('extra',[])}
        used=set();seen=set();retained=[]
        for values in vals[3:]:
            if not values[0]:continue
            d=dict(zip(vals[2],values));sku=clean(d['Get Wired SKU']);code=clean(cross[sku][1]);normalized=code.casefold()
            assert re.fullmatch(r'GW[A-Z]+-\d{3}',sku) and sku not in all_skus and normalized not in all_codes,sku
            all_skus.add(sku);all_codes.add(normalized);seen.add(sku)
            assert d['Selling Price'] is None and d['Stock Quantity'] is None and d['Price Display']==PRICE and d['Availability Status']=='Confirmation Required',sku
            path=folder+'/'+clean(d['Image Path']) if d['Image Path'] else None
            image=None
            if path:
                assert path==folder+'/Images/'+sku+'.png' and path in members and path not in used,sku
                used.add(path);image=members[path];digest=sha(image);assert digest not in all_images,sku
                all_images.add(digest)
                with Image.open(io.BytesIO(image)) as im:
                    assert im.mode=='RGBA' and im.size==(800,800);im.verify()
                with Image.open(io.BytesIO(image)) as im:
                    lo,hi=im.getchannel('A').getextrema();assert lo==0 and hi>0
            discontinued=any(STOP.search(clean(v)) for v in list(values)+list(cross[sku][2:]))
            if not image or discontinued or d['Verification Status']!='Verified' or sku in extra:
                held[sku]='Missing image' if not image else 'Discontinued' if discontinued else 'Source review required' if d['Verification Status']!='Verified' else 'Additional catalogue audit exception'
                continue
            retained.append(sku)
            if not out:continue
            if sku in base_by:
                assert category not in MAP and base_by[sku]['category']==category
                published.append(base_by[sku]);continue
            assert category in MAP,sku
            def safe(v):
                v=clean(v)
                v=re.sub(r'(?<!\w)'+re.escape(code)+r'(?!\w)','',v,flags=re.I)
                v=re.sub(r'Accessories Spares Centre(?: \(Pty\) Ltd)?','',v,flags=re.I)
                return re.sub(r'\s+',' ',v).strip(' ,;')
            title=safe(d['Product Name']);desc=safe(d['Product Description'])
            assert title and desc,sku
            specs={k:safe(d.get(k)) for k in ('Technical Specifications','Dimensions','Voltage','Wattage','Product Type') if safe(d.get(k))}
            fit={k:safe(d.get(k)) for k in ('Vehicle Make','Vehicle Model','Vehicle Year Range','Engine Compatibility') if safe(d.get(k))}
            relative='assets/new-parts/'+sku+'.webp'
            published.append({'publicSku':sku,'category':category,'subcategory':safe(d['Subcategory']),'title':title,'description':desc,'brand':safe(d['Brand']),'specifications':specs,'fitment':fit,'imageUrl':relative,'priceDisplay':PRICE,'availabilityDisplay':'Availability to confirm','warranty':'Product specific warranty'})
            jobs.append((relative,image))
        wb.close()
        assert seen==set(cross) and len(seen)==cfg['source'] and used=={n for n in members if n.endswith('.png')},category
        assert len(retained)==cfg['expected'],(category,len(retained),cfg['expected'])
        counts[category]=len(retained)
    assert len(all_skus)==len(all_codes)==1257 and len(held)==96 and sum(counts.values())==1161
    assert held.get('GWCM-108')=='Discontinued' and sum(x=='Missing image' for x in held.values())==3
    if out:
        def convert(job):
            rel,raw=job;dest=out/rel;dest.parent.mkdir(parents=True,exist_ok=True)
            with Image.open(io.BytesIO(raw)) as im:im.save(dest,'WEBP',quality=88,method=4)
            with Image.open(dest) as im:assert im.size==(800,800);im.verify()
        with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(convert,jobs))
        assert len(published)==1161 and len({p['publicSku'] for p in published})==1161
    print('ASC_RECONCILED',json.dumps({'source':1257,'retained':1161,'withheld':96,'counts':counts,'reasons':dict(Counter(held.values()))},sort_keys=True),flush=True)
    return published,counts,held
def integrate(out,rows,counts,marker):
    payload=out/'assets/new-parts-review.json'
    tax=out/'assets/category-tree.json';tree=json.loads(tax.read_text());cats=tree['categories'];by={c['id']:c for c in cats}
    def node(cid,name,parent,art=None):
        if cid not in by:
            by[cid]={'id':cid,'name':name,'parent_id':parent,'active':True,'sort_order':50,'slug':slug(name),'direct_active_products':0}
            cats.append(by[cid])
        c=by[cid];assert c.get('parent_id')==parent
        c.update(name=name,active=True)
        if art:c['imageUrl']=art
        return c
    node(TOOLS,'Workshop Tools & Equipment',None)
    for p in rows:
        group=p['category']
        if group not in MAP:continue
        cid,parent=MAP[group]
        root=node(cid,group,parent,p['imageUrl'])
        root.pop('nativeParts',None)
        root['nativeBranch']=True
        sub=p['subcategory'];assert sub
        leaf=cid+'-'+slug(sub)
        c=node(leaf,sub,cid,p['imageUrl']);c['nativeParts']=True
        c['direct_active_products']+=1;p['categoryId']=leaf
    for cid in (AUTO,CARE,TOOLS):
        children=[p for p in rows if p['category'] in MAP and MAP[p['category']][1]==cid]
        if children:by[cid]['imageUrl']=children[0]['imageUrl']
    assert sum(c['direct_active_products'] for c in cats)==1780
    assert all((out/p['imageUrl']).is_file() for p in rows)
    payload.write_text(json.dumps({'records':sorted(rows,key=lambda p:p['publicSku'])},ensure_ascii=False))
    tax.write_text(json.dumps(tree,ensure_ascii=False))
    f=out/'index-new.html';h=f.read_text()
    h=replace(h,"'f98e7589-20a0-4825-9707-2680d29e5cb6'];","'f98e7589-20a0-4825-9707-2680d29e5cb6','owner-workshop-tools'];")
    f.write_text(h)
    f=out/'preview-category.html';h=f.read_text()
    h=replace(h,"['Car Care & Accessories','f98e7589-20a0-4825-9707-2680d29e5cb6']];","['Car Care & Accessories','f98e7589-20a0-4825-9707-2680d29e5cb6'],['Workshop Tools & Equipment','owner-workshop-tools']];")
    h=replace(h,"let href=c.nativeParts?","let href=c.nativeBranch?'preview-category.html?id='+encodeURIComponent(c.id):c.nativeParts?")
    f.write_text(h)
    marker['commit']=os.environ['GITHUB_SHA'];marker['new_parts']={'source_records':1257,'review_records':1161,'withheld':96,'categories':counts,'total_native_products':1780,'catalogue_sha256':sha(payload.read_bytes())}
    (out/'qa-build-result.json').write_text(json.dumps(marker))
    print('NATIVE_ASC_READY',1780,flush=True)
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--audit-only':
        scan(Path(sys.argv[2]));sys.exit(0)
    out=Path('stocked-preview')
    marker=unpack(Path('baseline/Get-Wired-AutoWorx-Axxess-full-store.zip'),out)
    rows,counts,held=scan(Path('source/suppliers/ASC'),out)
    integrate(out,rows,counts,marker)
