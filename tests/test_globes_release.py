import json, sys, unittest, tempfile, hashlib, zipfile
from pathlib import Path
from copy import deepcopy
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from reviewed_globes import review_catalogue, EDITS
from verify_single_store import verify, check_globe_conflicts

class Review(unittest.TestCase):
    def setUp(self):
        self.rows=json.loads((ROOT/'releases/asc-revision2/public-manifest.json').read_text(encoding='utf8'))['records']
        self.parts={'records':[dict(publicSku=r['catalogue_ref'],title=r['name'],description=r['description'],category=r['category'],specifications=r['specifications'],imageUrl=r['image_path']) for r in self.rows]}

    def test_rebuild(self):
        original=deepcopy(self.parts)
        for r in original['records']:
            if r['publicSku'] in EDITS:
                source, old, *_ = EDITS[r['publicSku']]
                r.update(title='Source',description=source)
                if old: r['specifications']['Wattage']=old
        self.assertEqual(review_catalogue(original),self.parts)
        self.assertEqual(review_catalogue(self.parts),self.parts)
        original['records'][89]['description']='unexpected'
        with self.assertRaises(ValueError): review_catalogue(original)
        self.assertEqual(len(self.rows),354)
        self.assertEqual(len({r['public_sku'] for r in self.rows}),354)
        for r in self.rows:
            self.assertEqual(r['specifications']['price_status'],'QUOTE_REQUIRED')
            self.assertEqual(r['specifications']['price_display'],'Price On Request due to Limited Stock and Availability')

    def test_conflicting_sources(self):
        issues=check_globe_conflicts(self.parts['records'], {r['image_path']:r['image_sha256'] for r in self.rows})
        self.assertEqual([x.split()[0] for x in issues],['GWAG-072','GWAG-120'])
        self.assertEqual(check_globe_conflicts([],{}),[])

    def test_zip(self):
        quotes=[dict(reference=r['catalogue_ref'],public_sku=r['public_sku']) for r in self.rows]
        files={r['image_path']:b'fixture' for r in self.rows}
        files.update({k:b'fixture' for k in ['index.html','index-new.html','quotation-basket.html','.htaccess']})
        files['assets/new-parts-review.json']=json.dumps(self.parts).encode()
        files['assets/audio-catalogue-primary-preview.json']=b'{"records":[]}'
        def run():
            files['assets/gw-quotation-catalogue.json']=json.dumps(quotes).encode()
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'fixture.zip'
                with zipfile.ZipFile(path,'w') as z:
                    for k,v in files.items(): z.writestr(k,v)
                digest=lambda b: hashlib.sha256(b).hexdigest()
                return verify(path,dict(zip_sha256=digest(path.read_bytes()),files={k:digest(v) for k,v in files.items()},asc=354,audio=0,products=354,preview_only=True))
        self.assertEqual(run(),(354,0,354))
        for name in ['backup/index.html','store (2).html','old.zip','catalogue.PDF','source.xlsm','assets/.env','INDEX.HTML','../escape']:
            files[name]=b'copy'
            with self.assertRaises(ValueError): run()
            del files[name]
        for header in [b'%PDF-1.4',b'PK\x03\x04']:
            files['assets/renamed.webp']=header
            with self.assertRaisesRegex(ValueError, 'Disguised source'): run()
        del files['assets/renamed.webp']
        quotes[0]['public_sku']=quotes[1]['public_sku']
        with self.assertRaises(ValueError): run()

if __name__=='__main__': unittest.main()
