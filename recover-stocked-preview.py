"""Recover the exact already-verified public 619-product candidate; never approve new products."""
import hashlib
import importlib.util
import json
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor

BASE = 'https://1f1dd912.get-wired-autoworx-store.pages.dev'
SOURCE_COMMIT = 'f2686c075a2a11e6b7267bfae41eaef8c9b0cd60'
COUNTS = {'products': 619, 'discounted': 464, 'unchanged': 155}
policy_spec = importlib.util.spec_from_file_location('policy', Path(__file__).with_name('stocked-preview-policy.py'))
policy = importlib.util.module_from_spec(policy_spec)
policy_spec.loader.exec_module(policy)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(row):
    brand, model = row['brand'], row['modelNumber']
    assert isinstance(brand, str) and brand.strip() and isinstance(model, str) and model.strip()
    return brand.strip().casefold(), model.strip().casefold()


def verify_snapshot(marker, catalogue_bytes, primary):
    assert marker.get('commit') == SOURCE_COMMIT and marker.get('preview_only') is True and marker.get('result') == 'PASS'
    assert all(marker.get(k) == v for k, v in COUNTS.items()), 'Unexpected approved snapshot counts'
    assert sha(catalogue_bytes) == marker.get('catalogue_sha256'), 'Approved catalogue hash mismatch'
    script = catalogue_bytes.decode('utf-8')
    prefix = 'window.catalogue='
    assert script.startswith(prefix) and script.endswith(';'), 'Invalid catalogue wrapper'
    products = json.loads(script[len(prefix):-1])
    assert isinstance(products, list) and len(products) == COUNTS['products']
    assert isinstance(primary.get('records'), list) and len(primary['records']) == COUNTS['products']
    records = {identity(r): r for r in primary['records']}
    assert len(records) == COUNTS['products'], 'Duplicate product in primary route data'
    assert len({identity(p) for p in products}) == COUNTS['products'], 'Duplicate product in verified catalogue'
    assert sum(p.get('discountPercent') == 5 for p in products) == COUNTS['discounted']
    assert sum(p.get('discountPercent') == 0 for p in products) == COUNTS['unchanged']
    safe = []
    for product in products:
        row = records[identity(product)]
        for field in policy.PRODUCT_FIELDS:
            if field in product:
                assert row.get(field) == product[field], ('Route data differs from verified catalogue', identity(product), field)
        assert row.get('division') == 'Car Audio' and row.get('collection') == 'Car Audio & Video'
        projected = policy.project_product(row, product)
        assert projected.get('imageUrl'), 'Missing or unsafe approved image'
        safe.append(projected)
    return safe


def fetch(relative, limit=15_000_000):
    assert relative and not relative.startswith('/') and '..' not in relative.split('/')
    address = BASE + '/' + quote(relative, safe='/')
    with urlopen(Request(address, headers={'User-Agent': 'Get-Wired-preview-verification/1.0'}), timeout=30) as response:
        assert urlsplit(response.geturl()).netloc == urlsplit(BASE).netloc, 'Unexpected snapshot redirect'
        data = response.read(limit + 1)
    assert len(data) <= limit, 'Snapshot response exceeds limit'
    return data


def recover(root):
    root = Path(root)
    marker = json.loads(fetch('qa-build-result.json', 100_000))
    catalogue = fetch('catalogue.js')
    primary = json.loads(fetch('assets/audio-catalogue-primary-preview.json'))
    rows = verify_snapshot(marker, catalogue, primary)
    # Local product photos are recovered from the immutable deployment, not guessed from another model.
    local = sorted({r['imageUrl'] for r in rows if r['imageUrl'].startswith('assets/')})
    def image(relative):
        assert policy.public_url(relative, local=True) == relative
        assert Path(relative).suffix.lower() in {'.jpg', '.jpeg', '.png', '.webp', '.gif'}, 'Unexpected local product image type'
        data = fetch(relative, 8_000_000)
        from PIL import Image
        import io
        with Image.open(io.BytesIO(data)) as im:
            im.verify()
        target = root / relative
        assert target.resolve().is_relative_to(root.resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return relative, sha(data)
    with ThreadPoolExecutor(max_workers=6) as pool:
        asset_hashes = dict(pool.map(image, local))
    safe_path = root/'assets/audio-catalogue-primary-preview.json'
    safe_path.parent.mkdir(parents=True, exist_ok=True)
    safe_path.write_text(json.dumps({'records': rows}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    proof = {'source_commit': SOURCE_COMMIT, 'source_catalogue_sha256': sha(catalogue), 'safe_primary_sha256': sha(safe_path.read_bytes()), 'local_asset_sha256': asset_hashes, **COUNTS}
    (root/'approved-snapshot-proof.json').write_text(json.dumps(proof, sort_keys=True), encoding='utf-8')
    print('APPROVED_PUBLIC_SNAPSHOT_RECOVERED', len(rows), 'local_images', len(asset_hashes), 'verified_catalogue_sha256', sha(catalogue), flush=True)


if __name__ == '__main__':
    recover('review-artifact')
