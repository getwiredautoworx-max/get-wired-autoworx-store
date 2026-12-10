"""Package the tested, complete customer-view build for Axxess, not a partial overlay.
No credentials, database changes, source catalogues, or trading activation.
"""
import hashlib,json,os,zipfile,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,urlopen
from urllib.parse import quote
root=Path('stocked-preview')
out=Path('release-output');out.mkdir(exist_ok=True)
marker=json.loads((root/'qa-build-result.json').read_text())
assert marker['preview_only'] is True and marker['result']=='PASS'
assert marker['commit']==os.environ['GITHUB_SHA']
audio=json.loads((root/'assets/audio-catalogue-primary-preview.json').read_text())['records']
parts=json.loads((root/'assets/new-parts-review.json').read_text())['records']
assert len(audio)==619 and len(parts)==537 and marker['new_parts']['total_native_products']==1156
assert len({p['publicSku'] for p in parts})==537
assert all(p['priceDisplay']=='Price On Request due to Limited Stock and Availability' for p in parts)
assert hashlib.sha256((root/'assets/new-parts-review.json').read_bytes()).hexdigest()==marker['new_parts']['catalogue_sha256']
assert hashlib.sha256((root/'catalogue.js').read_bytes()).hexdigest()==marker['catalogue_sha256']
# Every product-local image is included; package only the already-tested public build.
for p in audio+parts:
    u=p['imageUrl']
    if u.startswith('assets/'):
        assert (root/u).is_file() and (root/u).resolve().is_relative_to(root.resolve()),u
files={}
allowed={'.html','.js','.css','.json','.png','.jpg','.jpeg','.webp','.gif','.svg','.ico','.woff','.woff2','.txt'}
for f in sorted(root.rglob('*')):
    if not f.is_file():continue
    rel=f.relative_to(root).as_posix()
    assert not f.is_symlink() and f.resolve().is_relative_to(root.resolve())
    assert rel=='_headers' or f.suffix.lower() in allowed,rel
    assert not any(x.startswith('.') or x.lower() in {'suppliers','staging','supabase','catalogue-review','catalogue-source','catalogue-audits','android-owner-app'} for x in Path(rel).parts),rel
    files[rel]=f.read_bytes()
assert all(n in files for n in ('index.html','owner-preview.html','index-new.html','preview-category.html','preview-audio.html','preview-audio-brand.html','preview-audio-products.html','assets/category-tree.json','qa-build-result.json'))
# For an existing immutable deployment, prove all shared customer build files
# match before calling this package the same preview. Marker alone identifies
# the new build run; keep the original hosted marker for the matching package.
existing=os.environ.get('GW_MATCH_EXISTING_PREVIEW','').strip()
if existing:
    assert re.fullmatch(r'https://[a-f0-9]+\.get-wired-autoworx-store\.pages\.dev',existing)
    def fetch(rel):
        with urlopen(Request(existing+'/'+quote(rel,safe='/'),headers={'User-Agent':'GetWired-Axxess-package/1.0'}),timeout=35) as r:
            return r.read(20_000_001)
    hosted=json.loads(fetch('qa-build-result.json'))
    assert hosted['commit']=='439be156bc9b27d61a231a0bea09699a550d6717'
    assert hosted['catalogue_sha256']==marker['catalogue_sha256'] and hosted['new_parts']['catalogue_sha256']==marker['new_parts']['catalogue_sha256']
    # Cloudflare consumes _headers instead of serving it. The remaining
    # HTML/JS/JSON/image assets must match exact bytes.
    compare=[n for n in files if n not in ('_headers','qa-build-result.json')]
    def check(rel):
        assert fetch(rel)==files[rel],('Hosted byte mismatch',rel)
    with ThreadPoolExecutor(max_workers=12) as pool:list(pool.map(check,compare))
    files['qa-build-result.json']=fetch('qa-build-result.json')
    print('AXXESS_MATCH_EXISTING_PREVIEW_PASS',existing,len(compare),flush=True)
# Apache-specific adapter is the only hosting change. Preserve the
# review-only client write guard and noindex; noindex is not authentication.
files['.htaccess']=b'Options -Indexes\nDirectoryIndex index.html\n<IfModule mod_headers.c>\nHeader always set X-Robots-Tag "noindex, nofollow"\nHeader always set X-Content-Type-Options "nosniff"\nHeader always set Referrer-Policy "no-referrer"\nHeader always set X-Frame-Options "SAMEORIGIN"\n</IfModule>\n'
files['robots.txt']=b'User-agent: *\nDisallow: /\n'
manifest={'build_commit':marker['commit'],'source_preview':existing or None,'preview_only':True,'products':1156,'audio':619,'asc':537,'files':{n:hashlib.sha256(v).hexdigest() for n,v in sorted(files.items())}}
archive=out/'Get-Wired-AutoWorx-Axxess-full-store.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for n,v in sorted(files.items()):z.writestr(n,v)
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None and set(z.namelist())==set(files)
    assert all(hashlib.sha256(z.read(n)).hexdigest()==d for n,d in manifest['files'].items())
manifest['zip_sha256']=hashlib.sha256(archive.read_bytes()).hexdigest()
(out/'release-manifest.json').write_text(json.dumps(manifest,indent=2))
print('AXXESS_FULL_STORE_PACKAGE_PASS',len(files),manifest['zip_sha256'],archive.stat().st_size,flush=True)
