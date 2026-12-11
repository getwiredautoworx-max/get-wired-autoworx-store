import hashlib,json,urllib.request,concurrent.futures
from pathlib import Path
m=json.loads(Path('baseline/release-manifest.json').read_text())
base='https://ec60a1a1.get-wired-autoworx-store.pages.dev'
names=['qa-build-result.json','owner-preview.html','index-new.html','preview-audio.html','preview-audio-brand.html','preview-audio-products.html','assets/category-tree.json','assets/new-parts-review.json','assets/audio-catalogue-primary-preview.json']+['assets/brand-logos/'+x+'.png' for x in ['drartex','focal','jvc','kenwood','pioneer']]
def check(n):
 req=urllib.request.Request(base+'/'+n,headers={'Accept-Encoding':'identity','User-Agent':'GetWired-release-verifier'})
 with urllib.request.urlopen(req,timeout=30) as r:b=r.read()
 assert hashlib.sha256(b).hexdigest()==m['files'][n],n
 return n
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:list(pool.map(check,names))
print('HOSTED_EXACT_RELEASE_HASH_PASS',len(names),m['products'],flush=True)
