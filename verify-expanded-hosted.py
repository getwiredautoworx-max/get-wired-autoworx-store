import json,hashlib,concurrent.futures,time,urllib.request,zipfile
from pathlib import Path
base='https://approved-storefront-preview.get-wired-autoworx-store.pages.dev'
m=json.loads(Path('release-output/release-manifest.json').read_text())
root=Path('stocked-preview')
def match(n):
    for i in range(15):
        try:
            req=urllib.request.Request(base+'/'+n+'?verify='+m['commit']+'-'+str(i),headers={'Accept-Encoding':'identity','Cache-Control':'no-cache'})
            with urllib.request.urlopen(req,timeout=30) as res:b=res.read()
            if hashlib.sha256(b).hexdigest()==m['files'][n]:return True
        except Exception:pass
        time.sleep(3)
    return False
paths=['qa-build-result.json','index-new.html','preview-category.html','assets/category-tree.json','assets/new-parts-review.json','assets/audio-catalogue-primary-preview.json']
for n in paths:assert match(n),n
rows=json.loads((root/'assets/new-parts-review.json').read_text())['records']
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    results=list(pool.map(match,[p['imageUrl'] for p in rows]))
assert all(results),(sum(results),len(results))
print('EXPANDED_HOSTED_RELEASE_PASS',len(rows),m['products'],flush=True)
