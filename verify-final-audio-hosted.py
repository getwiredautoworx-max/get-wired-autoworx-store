import json,hashlib,urllib.request,time
from pathlib import Path
m=json.loads(Path('release-output/release-manifest.json').read_text())
base='https://approved-storefront-preview.get-wired-autoworx-store.pages.dev'
names=['qa-build-result.json','preview-audio.html','preview-audio-brand.html','preview-audio-products.html','assets/category-tree.json','assets/new-parts-review.json','assets/audio-catalogue-primary-preview.json']+['assets/brand-logos/'+x+'.png' for x in ['drartex','focal','jvc','kenwood','pioneer']]
for n in names:
 for i in range(30):
  try:
   r=urllib.request.Request(base+'/'+n+'?v='+m['commit']+'-'+str(i),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with urllib.request.urlopen(r,timeout=20) as f:b=f.read()
   if hashlib.sha256(b).hexdigest()==m['files'][n]:break
  except Exception:pass
  time.sleep(3)
 else:raise RuntimeError(n)
print('HOSTED_TARGETED_QUALITY_PASS',m['products'],len(names))
