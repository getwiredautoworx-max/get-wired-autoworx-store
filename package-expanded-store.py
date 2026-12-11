import hashlib,json,zipfile
from pathlib import Path
root=Path('stocked-preview');out=Path('release-output');out.mkdir(exist_ok=True)
m=json.loads((root/'qa-build-result.json').read_text())
p=json.loads((root/'assets/new-parts-review.json').read_text())['records'];a=json.loads((root/'assets/audio-catalogue-primary-preview.json').read_text())['records']
assert len(p)==m['new_parts']['review_records'] and len(a)==619 and len({x['publicSku'] for x in p})==len(p)
assert all((root/x['imageUrl']).is_file() for x in p)
files={}
for f in root.rglob('*'):
    if f.is_file():
        rel=f.relative_to(root).as_posix()
        assert not f.is_symlink() and (rel=='_headers' or f.suffix.lower() in {'.html','.js','.css','.json','.png','.jpg','.jpeg','.webp','.gif','.svg','.ico','.woff','.woff2','.txt'})
        assert not any(x.startswith('.') or x.lower() in {'suppliers','staging','supabase','releases','android-owner-app'} for x in Path(rel).parts)
        files[rel]=f.read_bytes()
files['.htaccess']=b'Options -Indexes\nDirectoryIndex index.html\n<IfModule mod_headers.c>\nHeader always set X-Robots-Tag "noindex, nofollow"\nHeader always set X-Content-Type-Options "nosniff"\nHeader always set X-Frame-Options "SAMEORIGIN"\n</IfModule>\n<FilesMatch "^\\\\.">\nRequire all denied\n</FilesMatch>\n'
files['robots.txt']=b'User-agent: *\nDisallow: /\n'
zpath=out/'Get-Wired-AutoWorx-Axxess-full-store.zip'
with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in sorted(files.items()):z.writestr(n,b)
with zipfile.ZipFile(zpath) as z:
    assert z.testzip() is None and set(z.namelist())==set(files)
    assert all(z.read(n)==b for n,b in files.items())
(out/'release-manifest.json').write_text(json.dumps({'commit':m['commit'],'preview_only':True,'products':len(p)+619,'asc':len(p),'audio':619,'zip_sha256':hashlib.sha256(zpath.read_bytes()).hexdigest(),'files':{n:hashlib.sha256(b).hexdigest() for n,b in files.items()}},indent=2))
print('FULL_AXXESS_PACKAGE_VERIFIED',len(files),'INNER_ZIP_BYTES',zpath.stat().st_size,flush=True)
