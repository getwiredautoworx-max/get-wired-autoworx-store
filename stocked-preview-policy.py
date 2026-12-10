"""Customer-only stocked-preview projection; no source procurement records."""
import re
from pathlib import Path
from urllib.parse import urlsplit

# Route metadata required by the existing audio department/brand/type pages.
ROUTE_FIELDS = ('collection', 'division', 'brandDisplayName', 'imageStatus',
                'manufacturerProductName', 'name', 'manufacturerPage', 'manufacturerListingPage')
PRODUCT_FIELDS = ('brand', 'title', 'modelNumber', 'component', 'description',
                  'technicalSpecifications', 'imageUrl', 'reviewPrice',
                  'recommendedPrice', 'discountPercent', 'availabilityDisplay', 'unit')
FORBIDDEN = re.compile(r'supplier|dealer|wholesale|procurement|internal|cost|source|token|secret|password|stock|margin', re.I)
SUPPLIERS = re.compile(r'Planetworld|Audio\s+Connections', re.I)
STATIC_JSON = {'category-tree.json', 'store-category-hierarchy.json'}
EMPTY_JSON = {'audio-catalogue-secondary-preview.json': 'records',
              'auto-electrical-owner-preview.json': 'products',
              'product-image-treatment-sample.json': 'records'}
ASSET_SUFFIXES = {'.png', '.jpg', '.jpeg', '.webp', '.svg', '.gif', '.ico', '.css', '.js', '.woff', '.woff2'}


def clean_text(value):
    return SUPPLIERS.sub('supplier', value)


def clean_specs(value):
    if isinstance(value, dict):
        return {clean_text(k): clean_specs(v) for k, v in value.items()
                if isinstance(k, str) and not FORBIDDEN.search(k)}
    if isinstance(value, list):
        return [clean_specs(v) for v in value]
    if isinstance(value, str):
        return clean_text(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    raise ValueError('Unsupported specification value')


def public_url(value, *, local=False):
    if not isinstance(value, str) or not value or any(c in value for c in '\r\n\t\\'):
        return ''
    try:
        u = urlsplit(value)
    except ValueError:
        return ''
    if u.scheme == 'https' and u.hostname and not u.username and not u.password:
        return value
    if local and not u.scheme and not u.netloc and not u.query and not u.fragment:
        # Only direct, relative asset paths; reject encoded traversal and symlinks at copy time.
        if value.startswith('assets/') and '%' not in value and all(p not in ('', '.', '..') for p in value.split('/')):
            return value
    return ''


def project_product(review_record, priced_record):
    result = {}
    for field in ROUTE_FIELDS:
        v = review_record.get(field)
        if isinstance(v, str):
            result[field] = public_url(v) if field in ('manufacturerPage', 'manufacturerListingPage') else clean_text(v)
    for field in PRODUCT_FIELDS:
        if field not in priced_record:
            continue
        v = priced_record[field]
        if field == 'imageUrl':
            result[field] = public_url(v, local=True)
        elif field == 'technicalSpecifications':
            result[field] = clean_specs(v)
        elif isinstance(v, str):
            result[field] = clean_text(v)
        elif v is None or isinstance(v, (bool, int, float)):
            result[field] = v
        else:
            raise ValueError('Unexpected product field type: ' + field)
    # A catalogue price is not a current stock confirmation.
    result['availabilityDisplay'] = 'Availability to confirm'
    return result


def allowed_asset(relative):
    p = Path(relative)
    if p.is_absolute() or '..' in p.parts or any(part.startswith('.') for part in p.parts):
        return False
    if p.as_posix() in STATIC_JSON:
        return True
    return p.suffix.lower() in ASSET_SUFFIXES


from decimal import Decimal, ROUND_HALF_UP

def planetworld_price(rrp):
    """Owner rule 10 Dec 2026. RRP already includes VAT."""
    r = Decimal(str(rrp)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
    if not r.is_finite() or r <= 0:
        raise ValueError('Positive VAT-inclusive RRP required')
    discount = 10 if Decimal('1000') <= r <= Decimal('10000') else 5 if r > Decimal('10000') else 0
    return (r * (Decimal(100-discount)/100)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP), discount
