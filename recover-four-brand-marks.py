"""Recover only the four unresolved brand marks; retain already inspected JVC and Pioneer assets."""
import hashlib,io,json,re
from pathlib import Path
from urllib.parse import urljoin,urlparse,quote
import requests
from PIL import Image,ImageChops
from bs4 import BeautifulSoup
old=Path('prior');patch=old/'brand-patch';e=json.loads((old/'brand-quality-evidence.json').read_text())
assert e['sourceRelease']=='a671892e4ce2fd1d35b270836c3bcc83331eb655'
session=requests.Session();session.headers['User-Agent']='GetWiredCatalog/1.0 (catalogue brand verification)'
def get(url):
    r=session.get(url,timeout=15,stream=True);r.raise_for_status();data=bytearray()
    for c in r.iter_content(65536):
        data.extend(c)
        if len(data)>10_000_000:raise ValueError('oversize')
    return bytes(data),r.url
def commons(name):
    name=name.replace(' ','_');h=hashlib.md5(name.encode()).hexdigest()
    return 'https://upload.wikimedia.org/wikipedia/commons/'+h[0]+'/'+h[:2]+'/'+quote(name)
def png(raw):
    with Image.open(io.BytesIO(raw)) as im:
        im.load();assert im.width>=40 and im.height>=15
        rgba=im.convert('RGBA');assert rgba.getbbox()
        rgba=rgba.crop(rgba.getbbox());rgba.thumbnail((640,220))
        assert rgba.width/rgba.height>=1.3,'not horizontal brand artwork'
        bg=Image.new('RGBA',rgba.size,'white');bg.alpha_composite(rgba);rgb=bg.convert('RGB')
        diff=ImageChops.difference(rgb,Image.new('RGB',rgb.size,'white'))
        if not diff.getbbox() or max(hi for lo,hi in diff.getextrema())<30:
            bg=Image.new('RGBA',rgba.size,'#173650');bg.alpha_composite(rgba);rgb=bg.convert('RGB')
            assert ImageChops.difference(rgb,Image.new('RGB',rgb.size,'#173650')).getbbox()
        b=io.BytesIO();rgb.save(b,'PNG');return b.getvalue()
def page_assets(brand,page):
    raw,final=get(page);s=BeautifulSoup(raw,'html.parser')
    title=s.title.get_text(' ',strip=True).lower() if s.title else ''
    if brand=='DrArtex' and 'drartex' in re.sub(r'[^a-z]','',title) and 'logo' in title:
        for meta in s.select('meta[property="og:image"],meta[name="twitter:image"]'):
            if meta.get('content'):yield urljoin(final,meta['content']),final
        for img in s.select('.entry-content img, .attachment img, .entry-attachment img'):
            if img.get('src'):yield urljoin(final,img['src']),final
    token=brand.lower()
    for img in s.find_all('img'):
        src=img.get('src') or img.get('data-src') or '';alt=img.get('alt','')
        label=re.sub(r'[^a-z0-9]','',(src+' '+alt).lower())
        if token in label and ('logo' in label or alt.strip().lower()==token) and not re.search(r'partner|banner|product|dealer',str(alt),re.I):
            yield urljoin(final,src),final
    for match in re.finditer(r'https://assets\.planetworld\.co\.za/[^"\\\s<>]+',raw.decode('utf-8','ignore')):
        link=match.group(0).replace('&amp;','&')
        if token in link.lower() and 'logo' in link.lower() and re.search(r'\.(png|jpe?g|webp)(?:\?|$)',link,re.I):yield link,final
direct={
 'ONE':[('https://assets.planetworld.co.za/PW-Website/production/brands/one/one_logo.png','https://www.planetworld.co.za/one')],
 'Kenwood':[('https://upload.wikimedia.org/wikipedia/commons/thumb/0/07/Kenwood_Logo.svg/960px-Kenwood_Logo.svg.png','https://commons.wikimedia.org/wiki/File:Kenwood_Logo.svg'),('https://www.kenwood.com/common_global/img/common/menu_logo.png','https://www.kenwood.com/'),('https://origin.kenwood.com/common_global/img/top/logo_kenwood.png','https://www.kenwood.com/')],
 'Focal':[(commons('New Focal Black.png'),'https://commons.wikimedia.org/wiki/File:New_Focal_Black.png')],
 'DrArtex':[],
}
pages={'DrArtex':['https://www.caraudiowarehouse.co.za/13-4/','https://www.planetworld.co.za/drartex','https://drartex.com/'],'Focal':['https://www.planetworld.co.za/focal','https://www.focal-america.com/'],'Kenwood':['https://kenwood.eu/','https://www.kenwood-electronics.co.uk/'],'ONE':[]}
for brand in direct:
    record=e['logos'][brand];assert record['status']=='UNRESOLVED';sources=list(direct[brand])
    for page in pages[brand]:
        try:sources.extend(page_assets(brand,page))
        except Exception as ex:record['attempts'].append({'page':page,'reason':type(ex).__name__})
    for url,source in dict.fromkeys(sources):
        try:
            if urlparse(url).scheme!='https':continue
            raw,final=get(url);data=png(raw);path='assets/brand-logos/'+brand.lower()+'.png';f=patch/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
            record.update(status='CANDIDATE_LOCALIZED',sourcePage=source,sourceImage=final,sha256=hashlib.sha256(data).hexdigest());break
        except Exception as ex:record['attempts'].append({'source':url,'reason':str(ex)[:150]})
mapping={brand.lower():'/assets/brand-logos/'+brand.lower()+'.png' for brand,r in e['logos'].items() if r['status']=='CANDIDATE_LOCALIZED'}
for name in ['preview-audio.html','preview-audio-brand.html','preview-audio-products.html']:
    f=patch/name;h=f.read_text();pattern=r'(const GW_REVIEWED_BRAND_CANDIDATES=|const candidate=)\{[^}]*\};'
    h,n=re.subn(pattern,lambda m:m.group(1)+json.dumps(mapping)+';',h,count=1);assert n==1,name;f.write_text(h)
(old/'brand-quality-evidence.json').write_text(json.dumps(e,indent=2))
print('FOUR_BRAND_RECOVERY',json.dumps({b:e['logos'][b]['status'] for b in direct}),flush=True)
