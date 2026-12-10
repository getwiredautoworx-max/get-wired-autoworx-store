"""Build the exact owner-approved ASC production overlay (public assets only)."""
import hashlib,json,zipfile
from pathlib import Path
manifest=json.loads(Path('releases/asc-revision2/public-manifest.json').read_text())
rows=manifest['records']
assert len(rows)==354 and len({p['public_sku'] for p in rows})==354
files=['index-new.html','category.html','products.html','product.html','product-details.js','assets/progressive-store-enhancements.js','assets/catalogue-price-display.js','assets/category-tree.json']
for p in rows:
    path=Path(p['image_path'])
    assert path.as_posix()=='assets/products_webp/'+p['public_sku']+'.webp'
    assert hashlib.sha256(path.read_bytes()).hexdigest()==p['image_sha256']
    files.append(path.as_posix())
assert len(set(files))==362
out=Path('release-output');out.mkdir(exist_ok=True)
with zipfile.ZipFile(out/'ASC-production-Axxess-overlay.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in files:
        assert Path(f).is_file()
        z.write(f,f)
with zipfile.ZipFile(out/'ASC-production-Axxess-overlay.zip') as z:
    assert z.testzip() is None and len(z.namelist())==362
    assert not any(n.startswith(('suppliers/','releases/','supabase/')) for n in z.namelist())
print('ASC_PRODUCTION_OVERLAY_READY',len(files),hashlib.sha256((out/'ASC-production-Axxess-overlay.zip').read_bytes()).hexdigest())
