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
policy=json.loads(Path('source/catalogue-policies/asc-regulators.json').read_text())
regroute={x['sourceSubcategory']:x for x in policy['routing']}
bycode=defaultdict(set);identity={};allimages=defaultdict(set);selected={};selected_skus=set()
for pin in cfg['archives']:
    with archive(pin) as z:
        for n in z.namelist():
            pathcheck(n)
            if n.lower().endswith('.png'):
                sku=Path(n).stem
                if re.fullmatch(r'GW[A-Z0-9]+-\d{3}',sku):
                    raw=z.read(n);allimages[sha(raw)].add(sku)
                    if sku.startswith(('GWRG-','GWSG-')):
                        assert sku not in selected,sku
                        selected[sku]=raw
            if not n.lower().endswith('.xlsx'):continue
            wb=load_workbook(io.BytesIO(z.read(n)),read_only=True,data_only=True)
            refs=cross(wb);assert refs,n
            for sku,code in refs.items():
                assert code and sku not in identity,sku
                identity[sku]=code.casefold();bycode[code.casefold()].add(sku)
            if 'Regulators_Store_Upload' in n or 'Stainless_And_Galvanised_Store_Upload' in n:
                vals=list(wb['Store Upload'].values)
                for v in vals[3:]:
                    if not v[0]:continue
                    d=dict(zip(vals[2],v));sku=clean(d['Get Wired SKU'])
                    if sku not in refs:continue
                    assert sku not in selected_skus
                    selected_skus.add(sku)
                    # Preserve original workbook; no supplier codes or prices in audit output.
                    selected[sku+'-row']=d
            wb.close()
assert len(selected_skus)==540 and len(identity)==4115
known={'GWRG-081','GWRG-082','GWRG-138','GWRG-139','GWRG-152','GWRG-153','GWRG-154','GWRG-155','GWSG-077','GWSG-078','GWSG-081','GWSG-119','GWSG-150','GWSG-151','GWSG-361','GWSG-363','GWSG-366','GWSG-368','GWSG-374'}
report=[];counts=Counter()
for sku in sorted(selected_skus):
    d=selected[sku+'-row'];group='Regulators' if sku.startswith('GWRG-') else 'Stainless & Galvanised'
    title=clean(d.get('Product Name'));desc=clean(d.get('Product Description'));sub=clean(d.get('Subcategory'))
    holds=[];raw=selected.get(sku)
    if len(bycode[identity[sku]])>1:holds.append('Canonical supplier identity overlap')
    if sku in known:holds.append('Prior explicit quality or safety hold')
    if clean(d.get('Verification Status'))!='Verified':holds.append('Source workbook review unresolved')
    if not title or not desc or not sub:holds.append('Incomplete identity')
    if re.search(r'\b(?:discon(?:tinued|tinuation)?|obsolete)\b',title+' '+desc,re.I):holds.append('Discontinued')
    if not raw or not clean(d.get('Image Path')).endswith('/'+sku+'.png'):holds.append('Missing or mismatched image')
    else:
        try:
            with Image.open(io.BytesIO(raw)) as im:
                assert im.mode=='RGBA' and im.size==(800,800);im.verify()
            with Image.open(io.BytesIO(raw)) as im:
                lo,hi=im.getchannel('A').getextrema();assert lo==0 and hi>0
        except Exception:holds.append('Image validation failed')
        if len(allimages[sha(raw)])>1:holds.append('Repeated image requires identity review')
    if group=='Regulators':
        route=regroute.get(sub)
        if not route:holds.append('Unmapped source subcategory')
        elif route.get('status') or 'Gas' in sub:holds.append('Gas pressure safety specifications')
        department=route['department'] if route else None
        category=route['category'] if route else sub
    else:
        department=None;category=sub
        # Do not guess departmental routing or publish load-bearing/safety claims.
        if re.search(r'\b(?:load|breaking|lifting|hoist|pulley|shackle|winch|towing|coupl(?:er|ing)|anchor|pressure|gas|brake|seat.?belt|steering|wheel stud)\b',title+' '+desc+' '+sub,re.I):
            holds.append('Safety-critical application or load rating')
    state='HOLD' if holds else 'CANDIDATE_REQUIRES_EDITORIAL_AND_ROUTING_CHECK'
    counts[group+' | '+state]+=1
    report.append({'sku':sku,'group':group,'category':category,'department':department,'status':state,'holds':holds})
assert len(report)==540
# Second pass: use original approved routing for regulators; classify only unambiguous
# low-risk hardware by its exact source subcategory, and preserve all previous holds.
eligible=[];review=[];summary=Counter();source_categories=Counter()
for record in report:
    if record['status']=='HOLD':continue
    sku=record['sku'];d=selected[sku+'-row']
    title=clean(d.get('Product Name'));desc=clean(d.get('Product Description'));sub=clean(d.get('Subcategory'))
    source_categories[record['group']+' | '+sub]+=1
    reason=[]
    if d.get('Selling Price') is not None or d.get('Stock Quantity') is not None:reason.append('Unexpected price/stock')
    if clean(d.get('Price Display'))!='Price On Request due to Limited Stock and Availability' or clean(d.get('Availability Status'))!='Confirmation Required':reason.append('Unexpected quote policy')
    if not title or not desc:reason.append('Incomplete product identity')
    if re.search(r'\b(?:approx(?:imately)?|unknown|unclear|unreadable|verify|review required|to be confirmed|illegible|truncated)\b',title+' '+desc,re.I):reason.append('Unresolved source wording')
    if record['group']=='Regulators':
        if sku in policy['canonicalDuplicates']:reason.append('Canonical identity already exists')
        dept=record['department'];cat=record['category']
        if not dept:reason.append('No approved regulator department')
        # Only title/description, never the unreliable extracted engine/voltage fields.
        # Avoid technical fitment claims without original catalogue corroboration.
        if sku in {'GWRG-024','GWRG-101'}:reason.append('Prior engine-field classification correction')
    else:
        # Preserve source subcategory, never infer stainless grade or a load rating.
        # Proposed general hardware department is a candidate, not a live category change.
        normalized=sub.casefold()
        dept=None;cat=sub
        if re.search(r'\b(?:marine|boat|outboard|anchor)\b',normalized):dept='Marine'
        elif re.search(r'\b(?:trailer|towing|towbar|tow bar)\b',normalized):dept='Trailer & Towing'
        elif re.search(r'\b(?:wheel weights?|tyre|tire|wheel accessories)\b',normalized):dept='Car Care & Accessories'
        elif re.search(r'\b(?:hinges?|clamps?|fasteners?|bolts?|nuts?|screws?|washers?|brackets?|handles?|clips?|hooks?|links?|chains?|shackles?|rigging|wire ropes?|pulleys?|turnbuckles?)\b',normalized):dept='Hardware & Fasteners'
        elif re.search(r'\b(?:tools?|pliers?|spanners?)\b',normalized):dept='Workshop Tools & Equipment'
        else:reason.append('Source category needs explicit routing')
        if sku in {'GWSG-003','GWSG-005','GWSG-006','GWSG-283'}:reason.append('Prior fractional dimension discrepancy')
        if re.search(r'\b(?:load|breaking|lifting|hoist|pulley|shackle|winch|towing|coupl(?:er|ing)|anchor|pressure|gas|brake|seat.?belt|steering|wheel stud)\b',title+' '+desc+' '+sub,re.I):reason.append('Safety-critical source corroboration')
    # Strip private code without disclosing the source key in output. No other text invented.
    code=identity[sku]
    def sanitize(value):
        return re.sub(r'\s+',' ',re.sub(r'(?<!\w)'+re.escape(code)+r'(?!\w)','',value,flags=re.I)).strip(' ,;')
    safe_title=sanitize(title);safe_desc=sanitize(desc)
    if not safe_title or not safe_desc:reason.append('Missing public-safe description')
    if reason:
        review.append({'sku':sku,'group':record['group'],'category':sub,'reasons':reason})
        summary[record['group']+' | additional hold']+=1
    else:
        eligible.append({'publicSku':sku,'department':dept,'category':cat,'title':safe_title,'description':safe_desc,'brand':'','specifications':{},'fitment':{},'priceDisplay':'Price On Request due to Limited Stock and Availability','availabilityDisplay':'Availability to confirm','warranty':'Product specific warranty','source_image_sha256':sha(selected[sku])})
        summary[record['group']+' | staged review candidate']+=1
assert len(eligible)+len(review)==402
assert len({p['publicSku'] for p in eligible})==len(eligible)
Path('regulator-hardware-editorial-review.json').write_text(json.dumps({'source_commit':cfg['source'],'summary':dict(summary),'source_subcategories':dict(source_categories),'candidates':eligible,'additional_holds':review,'publication_authorized':False},indent=2))
print('REGULATOR_HARDWARE_EDITORIAL_REVIEW',json.dumps(dict(summary)),flush=True)
print('REGULATOR_HARDWARE_CATEGORY_COUNTS',json.dumps(dict(source_categories)),flush=True)

Path('regulator-hardware-audit.json').write_text(json.dumps({'source_commit':cfg['source'],'counts':dict(counts),'records':report,'publication_authorized':False},indent=2))
print('REGULATOR_HARDWARE_TRIAGE',json.dumps(dict(counts)),flush=True)
