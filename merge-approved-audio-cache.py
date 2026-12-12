"""Merge the already-verified cache with the exact hosted-tested quotation release.
Retry only the two held conversions; never guess a replacement or change catalogue identity."""
import hashlib,io,json,os,re,shutil,zipfile,urllib.request,urllib.parse
from pathlib import Path
from PIL import Image,ImageOps
h=lambda b:hashlib.sha256(b).hexdigest()
base=Path('quote-release');manifest=json.loads((base/'release-manifest.json').read_text());assert manifest['commit']=='221ed964644dcf408679d687405cc291971aff01' and manifest['products']==3726
raw=(base/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes();assert h(raw)==manifest['zip_sha256']
root=Path('stocked-preview');root.mkdir(exist_ok=True)
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 assert set(z.namelist())==set(manifest['files'])
 for n,d in manifest['files'].items():
  assert not Path(n).is_absolute() and '..' not in Path(n).parts
  data=z.read(n);assert h(data)==d,n
  if n=='.htaccess':continue
  p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
cache=Path('cache');cm=json.loads((cache/'cache-manifest.json').read_text())
assert cm['expected']==617 and cm['cached']==615 and cm['held']==2 and cm['source_release_sha256']=='b213224315236844b16366defda2876805fd07e78620962f859db96921db9b7d'
mapping=json.loads(Path('reviewed-catalogue-transfer/identity-map.json').read_text())
assert len(mapping)==len(set(mapping.values()))==3726
audio=root/'assets/audio-catalogue-primary-preview.json';data=json.loads(audio.read_text());records=data['records']
by={mapping[p['brand']+':'+p['modelNumber']]:p for p in records}
remote={sku:p for sku,p in by.items() if p['imageUrl'].startswith('https://')}
assert len(by)==619 and len(remote)==617 and set(remote)=={x['public_sku'] for x in cm['records']}
hosts={urllib.parse.urlsplit(p['imageUrl']).hostname for p in remote.values()}
def check(url):
 p=urllib.parse.urlsplit(url)
 if p.scheme!='https' or p.hostname not in hosts or p.username or p.password or p.port not in (None,443):raise ValueError('Unexpected image origin')
class Redirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  check(newurl);return super().redirect_request(req,fp,code,msg,headers,newurl)
opener=urllib.request.build_opener(Redirect())
Image.MAX_IMAGE_PIXELS=25_000_000
def recover(url):
 check(url)
 with opener.open(urllib.request.Request(url,headers={'User-Agent':'Get Wired AutoWorx catalogue image validation','Accept':'image/*'}),timeout=30) as res:
  check(res.geturl());source=res.read(12_000_001)
 if len(source)>12_000_000:raise ValueError('Image too large')
 with Image.open(io.BytesIO(source)) as im:
  assert im.format in ('JPEG','PNG','WEBP') and im.width>=100 and im.height>=100 and im.width*im.height<=25_000_000 and getattr(im,'n_frames',1)==1
  im.load();im=ImageOps.exif_transpose(im).convert('RGBA' if 'A' in im.getbands() or 'transparency' in im.info else 'RGB')
  # WebP encoder's default drops hidden RGB beneath fully transparent pixels.
  # Exact=True preserves these too; use original decoded PNG if the exact check fails.
  dest=io.BytesIO();im.save(dest,format='WEBP',lossless=True,exact=True,method=4);payload=dest.getvalue();ext='webp'
  with Image.open(io.BytesIO(payload)) as verify:
   same=verify.size==im.size and verify.convert(im.mode).tobytes()==im.tobytes()
  if not same:
   dest=io.BytesIO();im.save(dest,format='PNG',optimize=True);payload=dest.getvalue();ext='png'
  with Image.open(io.BytesIO(payload)) as verify:assert verify.size==im.size and verify.convert(im.mode).tobytes()==im.tobytes()
  assert len(payload)<20_000_000
  return payload,ext,h(source),im.size
result=[]
for row in cm['records']:
 sku=row['public_sku'];p=remote[sku];url=p['imageUrl'];assert h(url.encode())==row['source_url_sha256']
 if row['status']=='CACHED':
  rel=row['image_path'].lstrip('/');assert rel=='assets/products_webp/'+sku+'.webp'
  payload=(cache/rel).read_bytes();assert h(payload)==row['sha256'] and len(payload)==row['bytes']
 else:
  try:
   payload,ext,source_sha,size=recover(url);rel='assets/products_webp/'+sku+'.'+ext
   row.update(status='CACHED',source_image_sha256=source_sha,image_path='/'+rel,sha256=h(payload),width=size[0],height=size[1],bytes=len(payload));row.pop('reason',None)
  except Exception as e:
   row['reason']=type(e).__name__+': '+str(e)[:160];result.append(row);continue
 f=root/rel;f.parent.mkdir(parents=True,exist_ok=True)
 if f.exists():assert h(f.read_bytes())==h(payload),sku
 else:f.write_bytes(payload)
 p['imageUrl']=rel;result.append(row)
audio.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
# Preserve all approved product data except image URLs. Existing two local references unchanged.
with zipfile.ZipFile(io.BytesIO(raw)) as z:original=json.loads(z.read('assets/audio-catalogue-primary-preview.json'))['records']
assert len(original)==len(records)==619
for old,new in zip(original,records):assert {k:v for k,v in old.items() if k!='imageUrl'}=={k:v for k,v in new.items() if k!='imageUrl'}
assert h((root/'owner-preview.html').read_bytes())==manifest['files']['owner-preview.html']
for n,d in manifest['files'].items():
 if n not in ('.htaccess','assets/audio-catalogue-primary-preview.json','qa-build-result.json'):assert h((root/n).read_bytes())==d,n
q=root/'qa-build-result.json';v=json.loads(q.read_text());cached=[x for x in result if x['status']=='CACHED'];held=[x for x in result if x['status']!='CACHED'];v.update(commit=os.environ['GITHUB_SHA'],audio_cache={'cached':len(cached),'held':len(held)});q.write_text(json.dumps(v))
# Internal reconciliation manifest outside public release.
Path('image-reference-reconciliation.json').write_text(json.dumps({'cached':len(cached),'held':len(held),'records':result,'database_updated':False},indent=2))
print('APPROVED_AUDIO_ASSET_MERGE',len(cached),'HELD',len(held),flush=True)
