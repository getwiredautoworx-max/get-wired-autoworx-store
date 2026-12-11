"""Read-only audit of the exact published thermostat release and all canonical ASC source groups."""
import json,zipfile,hashlib,io,re
from pathlib import Path,PurePosixPath
from collections import Counter,defaultdict
from openpyxl import load_workbook
sha=lambda b:hashlib.sha256(b).hexdigest()
def clean(v):return str(v).strip() if v is not None else ''
base=Path('baseline');m=json.loads((base/'release-manifest.json').read_text());arc=base/'Get-Wired-AutoWorx-Axxess-full-store.zip'
assert m['commit']=='d0541118fffc3ba1010200f83c2ba64dbc7c77e1' and m['products']==3146 and m['preview_only']
assert sha(arc.read_bytes())==m['zip_sha256']
out=Path('audit-site');out.mkdir()
with zipfile.ZipFile(arc) as z:
    assert z.testzip() is None and len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(m['files'])
    for name,digest in m['files'].items():
        p=PurePosixPath(name);assert not p.is_absolute() and '..' not in p.parts and '\\' not in name
        raw=z.read(name);assert sha(raw)==digest,name
        if name=='.htaccess':continue
        f=out/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(raw)
def read(n):return json.loads((out/n).read_text())
parts=read('assets/new-parts-review.json')['records'];audio=read('assets/audio-catalogue-primary-preview.json')['records'];cats=read('assets/category-tree.json')['categories']
by={c['id']:c for c in cats};assert len(by)==len(cats)
assert len(parts)==2527 and len(audio)==619
ids={p['publicSku'] for p in parts};assert len(ids)==len(parts)
count=Counter(p['categoryId'] for p in parts)
assert all(k in by and by[k]['active'] and by[k]['direct_active_products']==v for k,v in count.items())
assert sum(c['direct_active_products'] for c in cats)==3146
assert all((out/p['imageUrl']).is_file() for p in parts)
def chain(cid):
    path=[];seen=set()
    while cid is not None:
        assert cid in by and cid not in seen,cid
        seen.add(cid);c=by[cid];path.append(c['name']);cid=c['parent_id']
    return list(reversed(path))
totals=Counter()
for c in cats:
    chain(c['id'])
    n=c['direct_active_products'];cid=c['id']
    while cid is not None:
        totals[cid]+=n;cid=by[cid]['parent_id']
assert sum(totals[c['id']] for c in cats if c['parent_id'] is None)==3146
category_report=[{'id':c['id'],'path':' > '.join(chain(c['id'])),'direct':c['direct_active_products'],'total':totals[c['id']],'active':c['active'],'nativeParts':bool(c.get('nativeParts')),'nativeBranch':bool(c.get('nativeBranch'))} for c in cats]
for c in category_report:
    print('CATEGORY',json.dumps(c,ensure_ascii=False),flush=True)
source=[];all_skus=set();overlaps=[];empty_workbooks=[]
pins=json.loads(Path('covers-coils-pins.json').read_text())
for p in pins['archives']:
    raw=(Path('source')/p['path']).read_bytes()
    assert len(raw)==p['size'] and hashlib.sha1(('blob %d\0'%len(raw)).encode()+raw).hexdigest()==p['sha']
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for name in z.namelist():
            if not name.lower().endswith('.xlsx'):continue
            wb=load_workbook(io.BytesIO(z.read(name)),read_only=True,data_only=True)
            skus={clean(v[0]) for v in wb['SKU Cross-Reference'].values if re.fullmatch(r'GW[A-Z]+-\d{3}',clean(v[0]))}
            if not skus:
                empty_workbooks.append(name);continue
            overlap=sorted(all_skus.intersection(skus))
            if overlap:overlaps.append({'workbook':name,'skus':overlap})
            all_skus.update(skus);wb.close()
            matched=skus&ids
            entry={'source':Path(name).stem,'source_rows':len(skus),'visible':len(matched),'not_visible':len(skus-matched),'status':'NO_VISIBLE_PRODUCTS' if not matched else 'HAS_VISIBLE_PRODUCTS'}
            source.append(entry);print('SOURCE_COVERAGE',json.dumps(entry,ensure_ascii=False),flush=True)
assert ids<=all_skus
report={'release':m['commit'],'products':3146,'asc':2527,'audio':619,'populated_categories':sum(c['total']>0 for c in category_report),'empty_categories':sum(c['total']==0 for c in category_report),'source_workbooks':len(source),'source_groups_without_visible_products':sum(s['visible']==0 for s in source),'categories':category_report,'sources':source,'source_overlaps':overlaps,'empty_workbooks':empty_workbooks}
Path('category-audit.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
print('CATEGORY_SOURCE_AUDIT_SUMMARY',json.dumps({k:v for k,v in report.items() if k not in ('categories','sources')}),flush=True)
