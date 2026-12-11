import concurrent.futures,hashlib,json,zipfile,difflib,urllib.request,re
from pathlib import Path
from urllib.parse import quote
p=Path('baseline/Get-Wired-AutoWorx-Axxess-full-store.zip')
m=json.loads(Path('baseline/release-manifest.json').read_text())
assert m['commit']=='9cab96f48e074906fde1a93fee3ed764c77a0b5a' and m['products']==2937 and m['preview_only'] is True
assert hashlib.sha256(p.read_bytes()).hexdigest()==m['zip_sha256']
print('INNER_AXXESS_ZIP_BYTES',p.stat().st_size,flush=True)
z=zipfile.ZipFile(p)
paths=['qa-build-result.json','index-new.html','preview-category.html','assets/category-tree.json','assets/new-parts-review.json','assets/audio-catalogue-primary-preview.json','owner-preview.html','terms-and-conditions.html','returns-refunds.html','privacy-policy.html','quote-review-demo.html']
failed=[]
for base in ['https://50a87389.get-wired-autoworx-store.pages.dev','https://approved-storefront-preview.get-wired-autoworx-store.pages.dev']:
    for name in paths:
        expected=z.read(name)
        req=urllib.request.Request(base+'/'+name+'?verify='+m['commit'],headers={'User-Agent':'Get-Wired-release-verifier/1.0','Accept-Encoding':'identity','Cache-Control':'no-cache'})
        with urllib.request.urlopen(req,timeout=30) as res:
            actual=res.read()
            print('HOSTED_CHECK',base,name,res.geturl(),len(expected),len(actual),expected==actual,flush=True)
        if expected!=actual:
            failed.append((base,name))
            if name=='qa-build-result.json':
                print('EXPECTED_MARKER',expected.decode()[:2000], 'ACTUAL_MARKER',actual.decode(errors='replace')[:2000],flush=True)
            if name.endswith('.html'):
                for op,a,b,c,d in difflib.SequenceMatcher(None,expected.decode(),actual.decode(),autojunk=True).get_opcodes():
                    if op!='equal':
                        print('HTML_DIFF',op,repr(expected.decode()[a:b][:250]),repr(actual.decode()[c:d][:250]),flush=True)
    # Verify every ASC image against archive manifest and actual immutable or alias route.
    data=json.loads(z.read('assets/new-parts-review.json'))['records']
    assert len(data)==2318
    def check(row):
        name=row['imageUrl']
        req=urllib.request.Request(base+'/'+quote(name),headers={'User-Agent':'Get-Wired-release-verifier/1.0','Accept-Encoding':'identity'})
        with urllib.request.urlopen(req,timeout=30) as res:actual=res.read()
        return hashlib.sha256(actual).hexdigest()==m['files'][name]
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        results=list(pool.map(check,data))
    print('HOSTED_IMAGE_HASHES',base,sum(results),len(results),flush=True)
    if not all(results):failed.append((base,'images'))
assert not failed,failed
print('EXACT_HOSTED_RELEASE_PASS',flush=True)
