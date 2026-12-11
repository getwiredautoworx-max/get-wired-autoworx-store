"""Exact verified baseline, targeted brand repair only; no deploy."""
import hashlib,io,json,re,zipfile
from pathlib import Path,PurePosixPath
from urllib.parse import urljoin,urlparse
import requests
from PIL import Image,ImageChops
from bs4 import BeautifulSoup
root=Path('stocked-preview');root.mkdir();patch=Path('brand-patch');patch.mkdir()
base=Path('baseline');manifest=json.loads((base/'release-manifest.json').read_text())
raw=(base/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert manifest['commit']=='a671892e4ce2fd1d35b270836c3bcc83331eb655' and manifest['products']==3726 and sha(raw)==manifest['zip_sha256']
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    assert set(z.namelist())==set(manifest['files'])
    for n in z.namelist():
        p=PurePosixPath(n);assert not p.is_absolute() and '..' not in p.parts
        data=z.read(n);assert sha(data)==manifest['files'][n];f=root/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
rows=json.loads((root/'assets/audio-catalogue-primary-preview.json').read_text())['records']
assert len(rows)==619 and all(p.get('technicalSpecifications') and p.get('description') and p.get('priceDisplay') for p in rows)
assert len({(p['brand'],p['modelNumber']) for p in rows})==619
wire={p['modelNumber']:p for p in rows if p['modelNumber'] in ('46KW16400','KW16400p/m')}
assert set(wire)=={'46KW16400','KW16400p/m'} and wire['46KW16400']['unit']=='roll' and wire['KW16400p/m']['unit']=='metre' and wire['46KW16400']['imageUrl']==wire['KW16400p/m']['imageUrl']
session=requests.Session();session.headers['User-Agent']='Get Wired AutoWorx catalogue logo verification'
direct={
 'JVC':('https://assets.jvc.com/Logos/JVC_Logos/JVC%20Black%20JPG.jpg','https://assets.jvc.com/Logos/JVC_Logos/'),
 'Kenwood':('https://www.kenwood.com/common_global/img/top/logo_kenwood.png','https://www.kenwood.com/'),
}
pages={
 'DrArtex':['https://www.planetworld.co.za/drartex','https://drartex.com/'],
 'Focal':['https://www.focal.com/catalog/car-audio','https://www.focal-america.com/'],
 'ONE':['https://www.planetworld.co.za/one'],
 'Pioneer':['https://usa.pioneer/','https://www.pioneersouthafrica.co.za/'],
}
names={'DrArtex':'drartex','Focal':'focal','JVC':'jvc','Kenwood':'kenwood','ONE':'one','Pioneer':'pioneer'}
def get(url):
    res=session.get(url,timeout=18,stream=True);res.raise_for_status()
    data=bytearray()
    for c in res.iter_content(65536):
        data.extend(c)
        if len(data)>8_000_000:raise ValueError('asset exceeds size limit')
    return bytes(data),res.url
def logo_png(data):
    with Image.open(io.BytesIO(data)) as im:
        im.load();assert 50<=im.width<=6000 and 16<=im.height<=3000
        assert im.width/im.height>=1.3,'not a landscape brand mark'
        rgba=im.convert('RGBA');rgba.thumbnail((640,220))
        assert rgba.getbbox(), 'empty logo'
        bg=Image.new('RGBA',rgba.size,'white');bg.alpha_composite(rgba)
        rgb=bg.convert('RGB');assert ImageChops.difference(rgb,Image.new('RGB',rgb.size,'white')).getbbox(),'blank logo'
        b=io.BytesIO();rgb.save(b,'PNG');return b.getvalue()
def candidates(brand,url):
    data,final=get(url);s=BeautifulSoup(data,'html.parser');token=names[brand]
    for img in s.find_all('img'):
        src=img.get('src') or img.get('data-src') or ''
        alt=str(img.get('alt','')).strip().lower()
        name=urlparse(src).path.rsplit('/',1)[-1].lower()
        label=re.sub(r'[^a-z0-9]','',alt)
        fname=re.sub(r'[^a-z0-9]','',name)
        # Explicit brand+logo in alt or exact filename, not banners or product photographs.
        if token=='one':
            match=label in ('onelogo','onelogoofplanetworld') or bool(re.fullmatch(r'(?:one[-_ ]?logo|logo[-_ ]?one)\.(?:png|jpg|jpeg|webp)',name))
        else:
            match=(token in label and 'logo' in label) or (token in fname and 'logo' in fname)
        if not match or re.search(r'partner|dealer|banner|product|collection|white',alt+' '+name,re.I):continue
        u=urljoin(final,src)
        if urlparse(u).scheme=='https':yield u,final
evidence={'sourceRelease':manifest['commit'],'audioTechnicalSpecificationRecords':619,'sharedImageException':{'models':['46KW16400','KW16400p/m'],'manufacturer':'https://www.kicker.com/KW16400','reason':'Same 16 AWG cable; full roll versus per metre; both unit labels explicit'},'logos':{}}
mapping={}
for brand,slug in names.items():
    e={'status':'UNRESOLVED','attempts':[]};evidence['logos'][brand]=e
    sources=[direct[brand]] if brand in direct else []
    if brand in pages:
        for page in pages[brand]:
            try:sources.extend(candidates(brand,page))
            except Exception as exc:e['attempts'].append({'page':page,'reason':type(exc).__name__})
    for image,page in sources:
        try:
            data,final=get(image);png=logo_png(data);name='assets/brand-logos/'+slug+'.png';f=root/name;f.write_bytes(png)
            p=patch/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(png)
            mapping[brand.lower()]='/'+name;e.update(status='CANDIDATE_LOCALIZED',sourcePage=page,sourceImage=final,sha256=sha(png));break
        except Exception as exc:e['attempts'].append({'source':image,'reason':str(exc)[:160]})
evidence['logos']['Harness & Trims']={'status':'TEXT_CATEGORY_LABEL','reason':'Generic product family, not a manufacturer trademark.'}
# Localised candidates are explicitly review-only until their identity is inspected.
# Fail closed to readable text, not remote icon guesses or invented logos.
m=json.dumps(mapping)
for name in ['preview-audio.html','preview-audio-brand.html','preview-audio-products.html']:
    f=root/name;h=f.read_text()
    if name=='preview-audio.html':
        at=h.index('function brandButton(');h=h[:at]+'const GW_REVIEWED_BRAND_CANDIDATES='+m+';\n'+h[at:]
        old='const src=BRAND_LOGOS[key]||("https://cdn.simpleicons.org/"+slug);'
        assert h.count(old)==1
        h=h.replace(old,'const unresolved=["drartex","focal","harness & trims","jvc","kenwood","one","pioneer"]; const src=GW_REVIEWED_BRAND_CANDIDATES[normalized]||(unresolved.includes(normalized)?"":BRAND_LOGOS[key]||("https://cdn.simpleicons.org/"+slug));')
    else:
        old='function logo(b){const n=b.toLowerCase();';assert h.count(old)==1
        h=h.replace(old,'function logo(b){const n=b.toLowerCase();const candidate='+m+';if(candidate[n])return candidate[n];if(["drartex","focal","harness & trims","jvc","kenwood","one","pioneer"].includes(n))return "";')
    f.write_text(h);(patch/name).write_text(h)
for n,old in manifest['files'].items():
    if n not in ['preview-audio.html','preview-audio-brand.html','preview-audio-products.html'] and '/brand-logos/' not in n:assert sha((root/n).read_bytes())==old,n
Path('brand-quality-evidence.json').write_text(json.dumps(evidence,indent=2))
print('AUDIO_BRAND_CANDIDATES',json.dumps({b:e['status'] for b,e in evidence['logos'].items()}),flush=True)
