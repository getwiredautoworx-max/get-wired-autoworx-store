"""Cache exactly approved image URLs under canonical SKUs, never substitute.
Build-only; does not update live products, change the preview or assert new product identity."""
import hashlib,io,json,threading,time,zipfile,re,collections,urllib.request,urllib.parse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from PIL import Image
Image.MAX_IMAGE_PIXELS=25_000_000
h=lambda x:hashlib.sha256(x).hexdigest()
base=next(Path('baseline').rglob('release-manifest.json')).parent
m=json.loads((base/'release-manifest.json').read_text())
assert m['commit']=='2c6881913013fab080c5887aa6f9f4480cf5a64c' and m['products']==3726
raw=(base/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes()
assert h(raw)==m['zip_sha256']
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 data=z.read('assets/audio-catalogue-primary-preview.json')
 assert h(data)==m['files']['assets/audio-catalogue-primary-preview.json']
 rows=json.loads(data)['records']
mapping=json.loads(Path('reviewed-catalogue-transfer/identity-map.json').read_text())
assert len(mapping)==len(set(mapping.values()))==3726
remote=[x for x in rows if x['imageUrl'].startswith('https://')]
assert len(rows)==619 and len(remote)==617
hosts={urllib.parse.urlsplit(x['imageUrl']).hostname for x in remote}
assert None not in hosts
limits={x:threading.BoundedSemaphore(3) for x in hosts}
def check(url):
 p=urllib.parse.urlsplit(url)
 if p.scheme!='https' or p.hostname not in hosts or p.username or p.password or p.port not in (None,443):raise ValueError('Unapproved image origin')
 return p
class Redirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  check(newurl)
  return super().redirect_request(req,fp,code,msg,headers,newurl)
opener=urllib.request.build_opener(Redirect())
out=Path('audio-image-cache');assets=out/'assets/products_webp';assets.mkdir(parents=True,exist_ok=True)
urls=collections.defaultdict(list)
for p in remote:
 sku=mapping[p['brand']+':'+p['modelNumber']]
 assert re.fullmatch(r'GW-[0-9A-F]{8}',sku)
 urls[p['imageUrl']].append(sku)
def fetch(url):
 host=check(url).hostname
 with limits[host]:
  for attempt in range(2):
   try:
    req=urllib.request.Request(url,headers={'User-Agent':'Get Wired AutoWorx catalogue image validation','Accept':'image/*'})
    with opener.open(req,timeout=15) as r:
     check(r.geturl())
     if int(r.headers.get('Content-Length') or '0')>12_000_000:raise ValueError('Image too large')
     source=r.read(12_000_001)
    if len(source)>12_000_000:raise ValueError('Image too large')
    with Image.open(io.BytesIO(source)) as im:
     if im.format not in ('JPEG','PNG','WEBP') or im.width<100 or im.height<100 or im.width*im.height>25_000_000:raise ValueError('Invalid image format/dimensions')
     im.load()
     if getattr(im,'n_frames',1)!=1:raise ValueError('Animated image not permitted')
     # Lossless WebP, no upscaling or AI reconstruction. Preserve actual pixels.
     from PIL import ImageOps
     im=ImageOps.exif_transpose(im).convert('RGBA' if 'A' in im.getbands() or 'transparency' in im.info else 'RGB')
     original_size=im.size;dest=io.BytesIO();im.save(dest,format='WEBP',lossless=True,method=4);payload=dest.getvalue()
     if len(payload)>20_000_000:raise ValueError('Output exceeds hosting asset limit')
     with Image.open(io.BytesIO(payload)) as verify:
      verify.load()
      if verify.size!=original_size or verify.convert(im.mode).tobytes()!=im.tobytes():raise ValueError('Lossless conversion mismatch')
    results=[]
    for sku in urls[url]:
     path=assets/(sku+'.webp');path.write_bytes(payload)
     results.append(dict(public_sku=sku,image_path='/assets/products_webp/'+sku+'.webp',source_url_sha256=h(url.encode()),source_image_sha256=h(source),sha256=h(payload),width=original_size[0],height=original_size[1],bytes=len(payload),status='CACHED'))
    return results
   except Exception as e:
    last=type(e).__name__+': '+str(e)
    if attempt==0:time.sleep(0.5)
  return [dict(public_sku=sku,source_url_sha256=h(url.encode()),status='HELD',reason=last[:180]) for sku in urls[url]]
records=[]
with ThreadPoolExecutor(max_workers=10) as pool:
 for f in as_completed([pool.submit(fetch,u) for u in urls]):
  records.extend(f.result())
  if len(records)%50==0:print('CACHE_PROGRESS',len(records),flush=True)
assert len(records)==617 and len({x['public_sku'] for x in records})==617
cached=[x for x in records if x['status']=='CACHED'];held=[x for x in records if x['status']=='HELD']
for x in cached:assert h((out/x['image_path'].lstrip('/')).read_bytes())==x['sha256']
(out/'cache-manifest.json').write_text(json.dumps({'source_release_sha256':m['zip_sha256'],'expected':617,'cached':len(cached),'held':len(held),'records':sorted(records,key=lambda x:x['public_sku']),'live_database_updated':False},indent=2))
print('EXACT_APPROVED_AUDIO_CACHE_RESULT',len(cached),len(held),flush=True)
# Preserve successful assets and report any unreachable source. Never fabricate a replacement.
