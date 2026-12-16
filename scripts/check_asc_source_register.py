"""Offline validation of the December ASC review, independent of storefront publication."""
import csv
import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'reviews/asc-2026-12-16'


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def verify():
    with (BASE/'cards.csv').open(encoding='utf-8', newline='') as file:
        rows = list(csv.DictReader(file))
    sources = json.loads((BASE/'sources.json').read_text(encoding='utf-8'))
    manifest = json.loads((ROOT/'releases/asc-revision2/public-manifest.json').read_text(encoding='utf-8'))
    check(len({s['sha256'] for s in sources})==len(sources)==10, 'Source identity')
    check(sum(s['pages'] for s in sources)==120 and len(rows)==1649, 'Audit totals')
    for src in sources:
        family = [r for r in rows if r['family']==src['family']]
        check([int(r['source_ordinal']) for r in family]==list(range(1,src['cards']+1)), src['family'])
        check(sum(r['review']=='NO_SOURCE_PHOTO' for r in family)==src['no_source_photo'], 'Missing photos')
        position = Counter()
        for row in family:
            page = int(row['page'])
            position[page] += 1
            check(3<=page<=src['pages'] and position[page]==int(row['card_on_page']), 'Card order')
            check((int(row['photo_fragments'])==0)==(row['review']=='NO_SOURCE_PHOTO'), 'Photo state')
    expected = {r['catalogue_ref']:r['image_sha256'] for r in manifest['records']}
    actual = [r for r in rows if r['image_sha256']]
    check(len(actual)==len(expected)==len(manifest['records'])==354, 'Manifest count')
    check({r['reference']:r['image_sha256'] for r in actual}==expected, 'Image mismatch')
    check(sum(r['review']=='WITHHELD' for r in rows)==11, 'Hold count')
    check(sum(r['review'].startswith('VISUAL_') for r in rows)==50, 'Visual sample')
    check(sum(r['source_ordinal']==r['nearest_ordinal'] for r in actual)==336, 'Comparison drift')
    with (BASE/'intake.csv').open(encoding='utf8',newline='') as f:
        intake = list(csv.DictReader(f))
    mapped = {r['reference']:r for r in intake}
    check(len(mapped)==len(intake)==1257, 'Intake identities')
    check(len({r['intake_png_sha256'] for r in intake if r['intake_png_sha256']})==1254,'PNG hashes')
    prefixes=['GWST','GWCA','GWAG','GWAS','GWSW','GWAF','GWCM','GWFP']
    family_map = dict(zip((s['family'] for s in sources),prefixes))
    refs=set()
    for card in rows:
        if card['family'] not in family_map:
            continue
        ref = family_map[card['family']]+'-'+card['source_ordinal'].zfill(3)
        r = mapped.get(ref)
        if r:
            refs.add(ref)
        check(bool(r and r['intake_png_sha256'])==bool(int(card['photo_fragments'])),ref+' photo mismatch')
        if card['reference']:
            check(card['reference']==ref and (card['review']=='WITHHELD')==(r['review_status']=='workbook_review'),ref+' wrong hold')
    check(refs==set(mapped), 'Orphaned workbook row')
    check(Counter(r['reference'].split('-')[0] for r in intake if r['review_status']=='candidate')==
          dict(GWST=90,GWCA=77,GWAG=153,GWAS=97,GWSW=333,GWAF=183,GWCM=98,GWFP=122),'Candidate drift')
    check({r['reference'] for r in intake if r['review_status']=='spec_conflict'}=={'GWAG-072','GWAG-120'},'Conflict drift')
    print('Intake passed: 1257 rows, 1254 PNG hashes, 1153 candidates')
    print('ASC register passed: 10 PDFs, 1649 cards, 354 manifest images, 50 visual checks')


if __name__ == '__main__':
    verify()
