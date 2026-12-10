"""Restore the verified expanded review baseline; overlay only latest public policies and local demo.
No live database, payment, supplier or production changes.
"""
import hashlib,json,zipfile,shutil,os
from pathlib import Path,PurePosixPath
baseline=Path('baseline')
out=Path('stocked-preview')
manifest=json.loads((baseline/'release-manifest.json').read_text())
archive=baseline/'Get-Wired-AutoWorx-Axxess-full-store.zip'
sha=lambda b:hashlib.sha256(b).hexdigest()
assert manifest['commit']=='7622f5de65bdef7481ce479c614338c99b57b7b2'
assert manifest['preview_only'] is True and manifest['products']==2758 and manifest['asc']==2139 and manifest['audio']==619
assert sha(archive.read_bytes())==manifest['zip_sha256']
if out.exists():shutil.rmtree(out)
out.mkdir()
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(manifest['files'])
    for name,expected in manifest['files'].items():
        p=PurePosixPath(name)
        assert not p.is_absolute() and '..' not in p.parts and '\\' not in name
        data=z.read(name);assert sha(data)==expected,name
        if name=='.htaccess':continue
        assert name=='_headers' or p.suffix.lower() in {'.html','.js','.css','.json','.png','.jpg','.jpeg','.webp','.gif','.svg','.ico','.woff','.woff2','.txt'},name
        assert not any(x.startswith('.') or x.lower() in {'suppliers','staging','supabase','releases','android-owner-app','catalogue-source','catalogue-review'} for x in p.parts),name
        target=out/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
def read(name):return json.loads((out/name).read_text())
parts=read('assets/new-parts-review.json')['records'];audio=read('assets/audio-catalogue-primary-preview.json')['records']
assert len(parts)==2139 and len(audio)==619 and len({p['publicSku'] for p in parts})==2139
assert all((out/p['imageUrl']).is_file() and p['priceDisplay']=='Price On Request due to Limited Stock and Availability' for p in parts)
assert all((out/p['imageUrl']).is_file() for p in audio if p['imageUrl'].startswith('assets/'))
marker=read('qa-build-result.json')
assert marker['preview_only'] is True and marker['result']=='PASS'
assert marker['new_parts']['review_records']==2139
assert sha((out/'assets/new-parts-review.json').read_bytes())==marker['new_parts']['catalogue_sha256']
# Policies and demo are exact public files from the prior preview-control commit.
for name in ('terms-and-conditions.html','returns-refunds.html','privacy-policy.html','quote-review-demo.html'):
    data=Path(name).read_bytes()
    if name=='quote-review-demo.html':
        assert b'SAMPLE QUOTATION' in data and b'No transaction was made.' in data
        assert not any(t in data for t in (b'fetch(',b'XMLHttpRequest',b'supabase.co',b'wa.me'))
    (out/name).write_bytes(data)
owner=out/'owner-preview.html'
html=owner.read_text()
assert '</small></div>' in html
html=html.replace('</small></div>',' <a href="quote-review-demo.html" target="_blank" rel="noopener" style="color:#b5e4ff;font-weight:bold">REVIEW CHECKOUT</a> · <a href="terms-and-conditions.html" target="_blank" rel="noopener" style="color:#b5e4ff">TERMS</a> · <a href="returns-refunds.html" target="_blank" rel="noopener" style="color:#b5e4ff">RETURNS</a></small></div>',1)
owner.write_text(html)
marker.update(commit=os.environ['GITHUB_SHA'],baseline_commit=manifest['commit'],policy_source_commit='540c290a323f26000ff5ff7f86532037f49bdafa',quote_review_demo_only=True)
marker['policy_sha256']={name:sha((out/name).read_bytes()) for name in ('terms-and-conditions.html','returns-refunds.html','privacy-policy.html','quote-review-demo.html')}
(out/'qa-build-result.json').write_text(json.dumps(marker))
# No existing catalogue, prices, images or navigation files may change.
changed={'owner-preview.html','qa-build-result.json','terms-and-conditions.html','returns-refunds.html','privacy-policy.html','quote-review-demo.html','.htaccess'}
for name,digest in manifest['files'].items():
    if name not in changed:assert sha((out/name).read_bytes())==digest,name
print('VERIFIED_BASELINE_PRESERVED 2758 2139 619',flush=True)
