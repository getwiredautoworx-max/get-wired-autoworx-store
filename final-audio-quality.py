import hashlib,json,zipfile,re,os,io
from pathlib import Path
from PIL import Image
h=lambda b:hashlib.sha256(b).hexdigest()
base=Path('baseline')
m=json.loads((base/'release-manifest.json').read_text())
assert m['commit']=='a671892e4ce2fd1d35b270836c3bcc83331eb655' and m['products']==3726
z=zipfile.ZipFile(base/'Get-Wired-AutoWorx-Axxess-full-store.zip')
assert h((base/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes())==m['zip_sha256']
root=Path('stocked-preview')
for n,d in m['files'].items():
 b=z.read(n);assert h(b)==d,n
 if n!='.htaccess':
  p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
v=Path('visual')
p=v/'prior/brand-patch'
logos={'focal':'cd19eedbb0416813d14becd43816a81a74f54041fb902cbfa2b1ccf47212c2b6','jvc':'e2d7f1b29ba0e04b86ef8c88825865f558746de40ae6f1d4a17ffc2eb7db6f44','kenwood':'b1f6ff414d2be2cba21fa9fffb53f5de07eb0367d53a0f05e7891bede8adef7e','pioneer':'177587c6268873d68892559b7ba15eb73e9be918515bb7af94fe63b53fa23996'}
dest=root/'assets/brand-logos';dest.mkdir(parents=True,exist_ok=True)
for k,d in logos.items():
 b=(p/'assets/brand-logos'/f'{k}.png').read_bytes();assert h(b)==d,k
 (dest/f'{k}.png').write_bytes(b)
b=(v/'visual-review/drartex-2.png').read_bytes();assert h(b)=='72ca61bd4cb62e942065ccc2b18b69e4bda34b07f114d2488a127c84c6672a19'
im=Image.open(io.BytesIO(b));assert im.size==(980,712)
im=im.crop((271,127,707,218)).convert('RGB');assert h(im.tobytes())=='8494a2cbb8fda5a1246ca8a13d7070b57a712f674de576160f8196b6c5f752cc'
im.save(dest/'drartex.png')
names=[*logos,'drartex']
mapping=json.dumps({k:f'/assets/brand-logos/{k}.png' for k in names})
changed={'qa-build-result.json', '.htaccess'}
for n in ['preview-audio.html','preview-audio-brand.html','preview-audio-products.html']:
 s=(p/n).read_text()
 pattern=r'(const GW_REVIEWED_BRAND_CANDIDATES=|const candidate=)\{[^}]*\};'
 s,c=re.subn(pattern,lambda a:a.group(1)+mapping+';',s);assert c==1,(n,c)
 s=s.replace('normalized==="one"||normalized==="onenav"?"ONE / OneNav"','normalized==="one"?"ONE / OneNav & OneX":normalized==="onenav"?"OneNav"').replace('word.textContent=label;','word.textContent=displayLabel;')
 (root/n).write_text(s);changed.add(n)
f=root/'qa-build-result.json';q=json.loads(f.read_text());q.update(commit=os.environ['GITHUB_SHA'],baseline_commit=m['commit'],audio_brand_quality={'local_verified_logos':names,'family_label':'ONE / OneNav & OneX','category_label':'Harness & Trims'});f.write_text(json.dumps(q))
for n,d in m['files'].items():
 if n not in changed:assert h((root/n).read_bytes())==d,n
print('EXACT_BASELINE_PRESERVED',m['products'])
