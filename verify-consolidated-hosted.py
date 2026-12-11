"""Verify actual published files against exact package manifest; tolerate propagation only."""
import concurrent.futures,hashlib,json,time,urllib.request
from pathlib import Path
from urllib.parse import quote
root=Path('stocked-preview');m=json.loads(Path('release-output/release-manifest.json').read_text())
base='https://approved-storefront-preview.get-wired-autoworx-store.pages.dev'
def match(name,attempts=5):
    for i in range(attempts):
        try:
            req=urllib.request.Request(base+'/'+quote(name)+'?verify='+m['commit']+'-'+str(i),headers={'Accept-Encoding':'identity','Cache-Control':'no-cache','User-Agent':'Get-Wired-release-verifier/1.0'})
            with urllib.request.urlopen(req,timeout=20) as res:raw=res.read()
            if hashlib.sha256(raw).hexdigest()==m['files'][name]:return True
        except Exception:pass
        if i+1<attempts:time.sleep(4)
    return False
assert match('qa-build-result.json',45),'Release marker did not match after propagation'
names=['index-new.html','preview-category.html','owner-preview.html','terms-and-conditions.html','returns-refunds.html','privacy-policy.html','quote-review-demo.html','assets/category-tree.json','assets/new-parts-review.json','assets/audio-catalogue-primary-preview.json']
for name in names:assert match(name),name
parts=json.loads((root/'assets/new-parts-review.json').read_text())['records']
assert len(parts)==m['asc']
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:results=list(pool.map(match,[p['imageUrl'] for p in parts]))
assert all(results),(sum(results),len(results))
print('CONSOLIDATED_HOSTED_INTEGRITY_PASS',len(parts),m['products'],flush=True)
