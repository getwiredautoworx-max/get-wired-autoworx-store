"""Only rejected brand marks; visual evidence required before publication."""
import hashlib,io,json,re
from pathlib import Path
from urllib.parse import urljoin,urlparse
import requests
from PIL import Image,ImageDraw
from bs4 import BeautifulSoup
root=Path('prior');e=json.loads((root/'brand-quality-evidence.json').read_text());patch=root/'brand-patch';out=Path('visual-review');out.mkdir()
s=requests.Session();s.headers['User-Agent']='Mozilla/5.0 GetWiredCatalog/1.0'
def get(url):
 r=s.get(url,timeout=15);r.raise_for_status();assert len(r.content)<12_000_000;return r.content,r.url
def img(url):
 raw,final=get(url)
 with Image.open(io.BytesIO(raw)) as im:
  im.load();return im.convert('RGBA'),final
def save_logo(brand,im,bg,source,page):
 assert im.getbbox();im=im.crop(im.getbbox());im.thumbnail((640,220))
 background=Image.new('RGBA',im.size,bg);background.alpha_composite(im)
 b=io.BytesIO();background.convert('RGB').save(b,'PNG');raw=b.getvalue()
 path=patch/'assets/brand-logos'/(brand.lower()+'.png');path.write_bytes(raw)
 e['logos'][brand].update(status='VISUAL_REVIEW_REQUIRED',sourceImage=source,sourcePage=page,sha256=hashlib.sha256(raw).hexdigest())
# The manufacturer's original white mark requires a dark background, not white.
# Retry the exact source with the previously successful request identity; a failure cannot block DrArtex.
(patch/'assets/brand-logos/kenwood.png').unlink()
e['logos']['Kenwood']={'status':'UNRESOLVED','reason':'White-on-white candidate rejected'}
for url in ['https://www.kenwood.com/common_global/img/common/menu_logo.png','https://origin.kenwood.com/common_global/img/common/menu_logo.png','https://www.kenwood.com/common_global/img/top/logo_kenwood.png']:
 try:
  s.headers['User-Agent']='GetWiredCatalog/1.0 (catalogue brand verification)'
  im,final=img(url);save_logo('Kenwood',im,'#173650',final,'https://www.kenwood.com/');break
 except Exception as exc: print('KENWOOD_SOURCE_UNAVAILABLE',url,type(exc).__name__)
# ONE is the umbrella name in the approved supplier catalogue. A OneX-only mark is not accurate.
(patch/'assets/brand-logos/one.png').unlink()
e['logos']['ONE']={'status':'TEXT_FAMILY_LABEL','reason':'Planetworld ONE combines OneNav and OneX; source one_logo.png depicts only OneX. Retain accurate family name instead of substituting a sub-brand logo.','sourcePage':'https://www.planetworld.co.za/one'}
# Reject the retailer artwork. Only exact manufacturer/supplier imagery is a candidate.
(patch/'assets/brand-logos/drartex.png').unlink()
e['logos']['DrArtex']={'status':'UNRESOLVED','reason':'Retailer logo rejected after visual inspection','candidates':[]}
sources=[]
for page in ['https://www.planetworld.co.za/drartex','https://drartex.com/']:
 try:
  raw,final=get(page);h=raw.decode('utf-8','ignore');doc=BeautifulSoup(h,'html.parser')
  for el in doc.select('img'):
   src=el.get('src') or el.get('data-src') or '';alt=str(el.get('alt',''))
   if not src:continue
   if (alt.strip().lower()=='drartex' or 'logo' in (src+' '+alt).lower()) and not re.search(r'planetworld|facebook|pixel|tracking',src,re.I):
    u=urljoin(final,src)
    if urlparse(u).scheme=='https':sources.append((u,final))
   elif alt.strip().lower()=='drartex':sources.append((urljoin(final,src),final))
  for url in re.findall(r'https://assets\.planetworld\.co\.za/[^"\\\s<>]+',h):
   if 'drartex' in url.lower() and ('logo' in url.lower() or 'brand' in url.lower()) and re.search(r'\.(png|jpg|jpeg|webp)(?:\?|$)',url,re.I):sources.append((url.replace('&amp;','&'),final))
 except Exception as exc:print('DRARTEX_PAGE_ERROR',page,type(exc).__name__)
# A source graphic independently visually identified as DrARTEX; no invented logo.
sources.append(('https://static.wixstatic.com/media/cfe564_9212eee2b47b4893909f262fa7755ee0~mv2.jpeg/v1/crop/x_150%2Cy_0%2Cw_980%2Ch_712%2Cq_85%2Cenc_auto/cfe564_9212eee2b47b4893909f262fa7755ee0~mv2.jpeg','https://www.concept12v.co/about-1'))
for i,(url,page) in enumerate(dict.fromkeys(sources)):
 try:
  im,final=img(url);im.thumbnail((1400,1000));p=out/('drartex-'+str(i)+'.png');im.save(p)
  e['logos']['DrArtex']['candidates'].append({'file':p.name,'sourceImage':final,'sourcePage':page})
 except Exception as exc:print('DRARTEX_CANDIDATE_ERROR',url,type(exc).__name__)
(root/'brand-quality-evidence.json').write_text(json.dumps(e,indent=2))
print('VISUAL_BRAND_REVIEW_FILES',len(e['logos']['DrArtex']['candidates']),flush=True)
