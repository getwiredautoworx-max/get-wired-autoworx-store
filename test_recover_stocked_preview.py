import importlib.util
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('recover', Path(__file__).with_name('recover-stocked-preview.py'))
recover = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recover)

class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.products = [{'brand':'Kicker','modelNumber':f'M{i}','title':f'Product {i}','imageUrl':'https://example.com/photo.jpg','reviewPrice':950 if i<464 else 1000,'recommendedPrice':1000,'discountPercent':5 if i<464 else 0} for i in range(619)]
        self.primary = {'records':[dict(p, division='Car Audio', collection='Car Audio & Video', dealerCost=10, imageStatus='reviewed') for p in self.products]}
        self.raw = ('window.catalogue='+json.dumps(self.products)+';').encode()
        self.marker = {'commit':recover.SOURCE_COMMIT,'preview_only':True,'result':'PASS','catalogue_sha256':recover.sha(self.raw),**recover.COUNTS}
    def test_exact_snapshot(self):
        rows = recover.verify_snapshot(self.marker, self.raw, self.primary)
        self.assertEqual(len(rows),619)
        self.assertNotIn('dealerCost',rows[0])
        self.assertEqual(rows[0]['availabilityDisplay'],'Availability to confirm')
    def test_hash_and_commit_fail_closed(self):
        for marker,raw in [(dict(self.marker,commit='wrong'),self.raw),(self.marker,self.raw+b' ')]:
            with self.assertRaises(AssertionError): recover.verify_snapshot(marker,raw,self.primary)
    def test_missing_or_replaced_model(self):
        self.primary['records'][0]['modelNumber']='different'
        with self.assertRaises((AssertionError,KeyError)): recover.verify_snapshot(self.marker,self.raw,self.primary)
    def test_route_price_tamper(self):
        self.primary['records'][0]['reviewPrice']=1
        with self.assertRaises(AssertionError): recover.verify_snapshot(self.marker,self.raw,self.primary)
    def test_duplicate_or_missing_row(self):
        self.primary['records'][1]=self.primary['records'][0]
        with self.assertRaises(AssertionError): recover.verify_snapshot(self.marker,self.raw,self.primary)

if __name__ == '__main__': unittest.main()
