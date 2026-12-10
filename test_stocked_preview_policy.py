import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('policy', Path(__file__).with_name('stocked-preview-policy.py'))
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)

class PublicProjectionTests(unittest.TestCase):
    def setUp(self):
        self.review = {'division': 'Car Audio', 'collection': 'Car Audio & Video', 'imageStatus': 'official_manufacturer_image_verified_review_only', 'supplierName': 'Planetworld', 'dealerCost': 10, 'sourceSupplierWorkbookRow': 9, 'hasStock': True, 'unknownInternalField': 'private', 'manufacturerPage': 'https://example.com/model', 'description': 'internal description'}
        self.priced = {'brand': 'Kicker', 'title': 'Speaker', 'modelNumber': 'K1', 'component': 'Speakers', 'description': 'Audio Connections speaker', 'reviewPrice': 950, 'recommendedPrice': 1000, 'discountPercent': 5, 'imageUrl': 'assets/photos/k1.webp', 'availabilityDisplay': 'In stock', 'technicalSpecifications': {'Power': '100 W', 'dealerCost': 10, 'nested': [{'Source SKU': 'private', 'Impedance': '4 ohms'}]}}
    def test_owner_price_boundaries(self):
        from decimal import Decimal
        for rrp, expected, discount in [('999.99','999.99',0),('1000','900.00',10),('1000.05','900.05',10),('5000','4500.00',10),('10000','9000.00',10),('10000.01','9500.01',5),('15000','14250.00',5),('99','99.00',0),('5599','5039.10',10)]:
            self.assertEqual(policy.planetworld_price(rrp),(Decimal(expected),discount))
        for value in ['0','-1','NaN']:
            with self.assertRaises(ValueError):
                policy.planetworld_price(value)
    def test_preserves_routes_and_prices(self):
        p = policy.project_product(self.review, self.priced)
        self.assertEqual((p['division'], p['collection'], p['reviewPrice'], p['recommendedPrice'], p['discountPercent']), ('Car Audio', 'Car Audio & Video', 950, 1000, 5))
        self.assertEqual(p['imageUrl'], 'assets/photos/k1.webp')
        self.assertEqual(p['manufacturerPage'], 'https://example.com/model')
    def test_private_fields_and_stock_removed(self):
        p = policy.project_product(self.review, self.priced)
        for key in ('supplierName', 'dealerCost', 'sourceSupplierWorkbookRow', 'hasStock', 'unknownInternalField'):
            self.assertNotIn(key, p)
        self.assertEqual(p['availabilityDisplay'], 'Availability to confirm')
        self.assertEqual(p['description'], 'supplier speaker')
    def test_recursive_specs(self):
        p = policy.project_product(self.review, self.priced)
        self.assertEqual(p['technicalSpecifications'], {'Power': '100 W', 'nested': [{'Impedance': '4 ohms'}]})
    def test_urls(self):
        for value in ['javascript:alert(1)', 'data:image/svg+xml,abc', '//x.com/a', 'assets/../secret.png', 'assets/%2e%2e/secret.png', 'https://user:pass@example.com/a', 'assets\\secret.png']:
            self.assertEqual(policy.public_url(value, local=True), '', value)
        self.assertEqual(policy.public_url('https://example.com/image.png', local=True), 'https://example.com/image.png')
    def test_asset_allowlist(self):
        for value in ['product-source.json', 'data/private.json', 'source.xlsx', 'test.pdf', '../logo.png', '.hidden/a.js']:
            self.assertFalse(policy.allowed_asset(value), value)
        for value in ['brand-logos/logo.png', 'photos/product.webp', 'store-category-hierarchy.json', 'category-tree.json']:
            self.assertTrue(policy.allowed_asset(value), value)
    def test_no_unapproved_secondary_catalogue(self):
        self.assertEqual(policy.EMPTY_JSON, {'audio-catalogue-secondary-preview.json': 'records', 'auto-electrical-owner-preview.json': 'products', 'product-image-treatment-sample.json': 'records'})

if __name__ == '__main__':
    unittest.main()
