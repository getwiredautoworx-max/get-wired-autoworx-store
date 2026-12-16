"""Offline checks for the single Axxess review ZIP. No extraction or publication."""
from collections import Counter
from pathlib import PurePosixPath, Path
from zipfile import ZipFile
from hashlib import sha256
import json
import sys
import re
from reviewed_globes import review_catalogue


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(archive, manifest):
    require(manifest['preview_only'] is True, 'Review package only')
    with Path(archive).open('rb') as stream:
        digest = sha256()
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    require(digest.hexdigest() == manifest['zip_sha256'], 'Archive checksum')
    with ZipFile(archive) as z:
        names = z.namelist()
        require(len(names) == len(set(n.casefold() for n in names)), 'Duplicate filename')
        require(set(names) == set(manifest['files']), 'Manifest inventory')
        for n in names:
            p = PurePosixPath(n)
            require(not any(x.startswith('.') for x in p.parts) or n=='.htaccess', 'Hidden source '+n)
            require(str(p)==n and not p.is_absolute() and '..' not in p.parts and
                    not any(c in n for c in (':', chr(92))) and
                    (z.getinfo(n).external_attr >> 16) & 0o170000 != 0o120000, 'Unsafe path '+n)
            require(p.suffix.lower() not in {'.zip','.rar','.tar','.gz','.7z','.bak','.sql','.xlsx','.csv','.pdf','.xls','.xlsm','.docx','.psd','.py','.env'}
                    and not any(x.lower() in {'suppliers','backups','staging','releases','.git'} for x in p.parts),
                    'Unexpected source or backup '+n)
            require(not re.fullmatch(r'(?:index(?:-new)?|store|owner-preview)(?:[ _-]*(?:copy|backup|old|\(\d+\)))?\.html',p.name,re.I)
                    or n in {'index.html','store.html','owner-preview.html','index-new.html'},'Duplicate storefront '+n)
            require(sha256(z.read(n)).hexdigest()==manifest['files'][n], 'Changed file '+n)
        for name in ['index.html','index-new.html','quotation-basket.html','.htaccess']:
            require(name in names and z.getinfo(name).file_size, 'Missing '+name)
        parts = json.loads(z.read('assets/new-parts-review.json'))
        audio = json.loads(z.read('assets/audio-catalogue-primary-preview.json'))['records']
        quotes = json.loads(z.read('assets/gw-quotation-catalogue.json'))
        require(review_catalogue(parts)==parts, 'Apply reviewed globe descriptions before packaging')
        rows = parts['records']
        require((len(rows),len(audio),len(quotes))==(manifest['asc'],manifest['audio'],manifest['products'])
                and len(rows)+len(audio)==len(quotes), 'Catalogue totals')
        refs = Counter(q['reference'] for q in quotes)
        require(len(refs)==len(quotes)==len({q['public_sku'] for q in quotes}) and
                all(re.fullmatch('GW-[0-9A-F]{8}', q['public_sku']) for q in quotes),'Quotation identities')
        for row in rows:
            ref = row['publicSku']
            require(refs[ref]==1 and row['imageUrl'] in manifest['files'], 'Missing quote or image '+ref)
        # Never ship source material renamed as an image or a second nested store.
        for name in names:
            with z.open(name) as asset:
                header = asset.read(8)
            require(not header.startswith((b'%PDF-', b'PK\x03\x04', b'Rar!')), 'Disguised source '+name)
        return len(rows),len(audio),len(quotes)


def check_globe_conflicts(rows, hashes):
    issues = []
    for row in rows:
        ref = row['publicSku']
        if ref == 'GWAG-072' and '12V' in row['description'].upper() and '12-24V' in row['description'].upper():
            issues.append('GWAG-072 caption gives 12V and 12–24V. Verify voltage range.')
        if (ref == 'GWAG-120' and hashes.get(row['imageUrl']) == '7b632ec7a0eb64208e776d4280320e18794a7331bf43c16bd65ea7805371114a'
                and '1.2W' in row['description'].upper()):
            issues.append('GWAG-120 photo reads 12V 2W. Listing says 12V 1.2W. Verify the exact part.')
    return issues


if __name__ == '__main__':
    print('Verified ASC, audio and quotation counts', verify(sys.argv[1],json.loads(Path(sys.argv[2]).read_text(encoding='utf8'))))
    with ZipFile(sys.argv[1]) as archive:
        rows = json.loads(archive.read('assets/new-parts-review.json'))['records']
    issues = check_globe_conflicts(rows, json.loads(Path(sys.argv[2]).read_text(encoding='utf8'))['files'])
    if issues:
        raise SystemExit('Catalogue review required before release:\n' + '\n'.join(issues))
