import hashlib,io,json,os,zipfile,re,shutil
from pathlib import Path
base=Path('baseline');mfile=next(base.rglob('release-manifest.json'));base=mfile.parent;m=json.loads(mfile.read_text());assert m['commit']=='1a64e3920e6cdce2cad3961d41d20f6b2a1a24c3'
h=lambda b:hashlib.sha256(b).hexdigest()
raw=(base/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes();assert h(raw)==m['zip_sha256']
root=Path('stocked-preview')
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 for n,d in m['files'].items():
  b=z.read(n);assert h(b)==d,n
  if n=='.htaccess':continue
  p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
shutil.copyfile('gw-reference-shell.css',root/'assets/gw-shell/shell.css')
shutil.copyfile('gw-reference-shell.js',root/'assets/gw-shell/shell.js')
p=root/'owner-preview.html';s=p.read_text();s=re.sub(r'previewBuild=[^"&]+','previewBuild=3726-reference-shell-v3',s,count=1);p.write_text(s)
p=root/'qa-build-result.json';d=json.loads(p.read_text());d.update(commit=os.environ['GITHUB_SHA']);p.write_text(json.dumps(d))
for n,d in m['files'].items():
 if n not in ['.htaccess','assets/gw-shell/shell.css','assets/gw-shell/shell.js','owner-preview.html','qa-build-result.json']:assert h((root/n).read_bytes())==d,n
print('EXACT_SHELL_PRESERVED_VISUAL_ALIGNMENT',m['products'])
