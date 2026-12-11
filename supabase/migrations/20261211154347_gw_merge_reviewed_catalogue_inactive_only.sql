DO $gw_import$
DECLARE old_n integer; added_c integer; added_p integer;
BEGIN
 LOCK TABLE public.categories,public.products IN SHARE ROW EXCLUSIVE MODE;
 IF EXISTS(WITH e(part_name,digest,n) AS (VALUES ('categories.json','deb3f812a649ac0fecab56249b1f94f7',325),('products-00.json','2c4f4f03f35eca316f2fcc704baf6f05',200),('products-01.json','42d56567db67017243436ac056b89866',200),('products-02.json','e070f6a47344412285bcf4fae3eca8e5',200),('products-03.json','16d9252f90be3b882b22a1dd7ec07165',200),('products-04.json','a56dfdb49e258d92fe390e0ea30ce74d',200),('products-05.json','8d98fc6720ae640e3ec900bd532539e9',200),('products-06.json','b5013472f79a35014cefcd2db711d9e6',200),('products-07.json','b0b8084734c549ef4e546e524e4e8a39',200),('products-08.json','745dcecd3af327aa6f9f2c0d006b40f8',200),('products-09.json','077220a4b5266f476df9f7433d4bde42',200),('products-10.json','874b35a5762010eeed407dfc8239ba4d',200),('products-11.json','d6a9eeaa69c2c76c2ceb16b4881c0e9f',200),('products-12.json','1e95886a3e0a906a43333bf35f30a8a8',200),('products-13.json','e9438ad7ecd6e3f7a577a65263c37187',200),('products-14.json','e6b5f6fb0a3737778997e5ad4534e521',200),('products-15.json','e0e834421cea869888cbd8786bca12be',200),('products-16.json','1012c3c51d5afdbf079ea08c46484667',200),('products-17.json','5fa988d96d152177a631543aa029b64d',200),('products-18.json','06a61bcb6bd19896986486bc2483529a',126)) SELECT 1 FROM e FULL JOIN gw_private.catalogue_transfer_parts_20261211 t USING(part_name) WHERE e.digest IS DISTINCT FROM t.payload_md5 OR e.n IS DISTINCT FROM t.record_count OR md5(t.payload) IS DISTINCT FROM t.payload_md5) THEN RAISE EXCEPTION 'CATALOGUE_TRANSFER_HASH_MISMATCH'; END IF;
 CREATE TEMP TABLE gw_import_categories ON COMMIT DROP AS
 SELECT x.*,CASE WHEN x.id='b0ed4623-ae33-52e7-bf6d-dadec5c2d0a7'::uuid THEN 'aa530930-84c5-5a84-b1bb-1e2896d67f3b'::uuid ELSE x.id END AS target_id
 FROM gw_private.catalogue_transfer_parts_20261211 t CROSS JOIN LATERAL jsonb_to_recordset(t.payload::jsonb) x(id uuid,name text,slug text,parent_id uuid) WHERE t.part_name='categories.json';
 CREATE TEMP TABLE gw_import_products ON COMMIT DROP AS
 SELECT x.* FROM gw_private.catalogue_transfer_parts_20261211 t CROSS JOIN LATERAL jsonb_to_recordset(t.payload::jsonb)
 x(public_sku text,preview_reference text,category_id uuid,name text,description text,image_path text,specifications jsonb,fitment jsonb,brand text,display_price numeric,legacy_identity boolean)
 WHERE t.part_name LIKE 'products-%';
 IF (SELECT count(*) FROM gw_import_categories)<>325 OR (SELECT count(DISTINCT target_id) FROM gw_import_categories)<>325 OR (SELECT count(DISTINCT slug) FROM gw_import_categories)<>325 THEN RAISE EXCEPTION 'CATEGORY_COUNT_MISMATCH'; END IF;
 IF (SELECT count(*) FROM gw_import_products)<>3726 OR (SELECT count(DISTINCT public_sku) FROM gw_import_products)<>3726 OR (SELECT count(DISTINCT preview_reference) FROM gw_import_products)<>3726 OR (SELECT count(*) FROM gw_import_products WHERE legacy_identity)<>354 THEN RAISE EXCEPTION 'PRODUCT_COUNT_MISMATCH'; END IF;
 IF EXISTS(SELECT 1 FROM gw_import_categories s LEFT JOIN gw_import_categories p ON p.id=s.parent_id WHERE s.parent_id IS NOT NULL AND p.id IS NULL) OR EXISTS(SELECT 1 FROM gw_import_products p LEFT JOIN gw_import_categories c ON c.id=p.category_id WHERE c.id IS NULL) THEN RAISE EXCEPTION 'CATEGORY_REFERENCE_MISMATCH'; END IF;
 IF NOT EXISTS(SELECT 1 FROM public.categories WHERE id='aa530930-84c5-5a84-b1bb-1e2896d67f3b'::uuid AND slug='fuel-pumps' AND name='Fuel Pumps' AND parent_id='ba263c9f-d038-48bd-bca0-944f3ebdc5e9'::uuid) THEN RAISE EXCEPTION 'FUEL_PUMP_CATEGORY_ID_CHANGED'; END IF;
 IF EXISTS(SELECT 1 FROM gw_import_categories s JOIN public.categories c ON c.slug=s.slug AND c.id<>s.target_id) THEN RAISE EXCEPTION 'CATEGORY_SLUG_COLLISION'; END IF;
 SELECT count(*) INTO old_n FROM public.products;
 IF old_n NOT IN (354,3726) OR EXISTS(SELECT 1 FROM public.products WHERE active IS DISTINCT FROM false OR coalesce(stock_quantity,0)<>0 OR price<>0) THEN RAISE EXCEPTION 'LIVE_CATALOGUE_CHANGED_OR_TRADING_ACTIVE'; END IF;
 IF (SELECT md5(string_agg((l.specifications->>'Catalogue reference')||':'||l.public_sku,',' ORDER BY l.specifications->>'Catalogue reference')) FROM public.products l JOIN gw_import_products p USING(public_sku) WHERE p.legacy_identity) IS DISTINCT FROM '967e93c926fe5601d3044dd16d9c2bd9' THEN RAISE EXCEPTION 'LEGACY_IDENTITY_MISMATCH'; END IF;
 IF EXISTS(SELECT 1 FROM public.products l LEFT JOIN gw_import_products p USING(public_sku) WHERE p.public_sku IS NULL OR l.specifications->>'Catalogue reference' IS DISTINCT FROM p.preview_reference) THEN RAISE EXCEPTION 'UNEXPECTED_EXISTING_PRODUCT'; END IF;
 IF EXISTS(SELECT 1 FROM gw_import_products p JOIN public.products l ON l.sku=p.public_sku OR l.slug=lower(p.public_sku) WHERE l.public_sku<>p.public_sku) THEN RAISE EXCEPTION 'PRODUCT_SKU_OR_SLUG_COLLISION'; END IF;
 IF EXISTS(SELECT 1 FROM gw_import_products p WHERE p.public_sku !~ '^GW-[0-9A-F]{8}$' OR trim(coalesce(p.name,''))='' OR trim(coalesce(p.description,''))='' OR (p.image_path IS NOT NULL AND (p.image_path NOT LIKE 'assets/%' OR p.image_path LIKE '%..%'))) THEN RAISE EXCEPTION 'INVALID_PUBLIC_PRODUCT_DATA'; END IF;
 CREATE TEMP TABLE gw_existing_ids ON COMMIT DROP AS SELECT id,public_sku,category_id,name FROM public.products;
 INSERT INTO public.categories(id,name,slug,parent_id,active)
 SELECT s.target_id,s.name,s.slug,p.target_id,false FROM gw_import_categories s LEFT JOIN gw_import_categories p ON p.id=s.parent_id
 WHERE NOT EXISTS(SELECT 1 FROM public.categories c WHERE c.id=s.target_id);
 GET DIAGNOSTICS added_c=ROW_COUNT;
 INSERT INTO public.products(category_id,name,slug,sku,public_sku,description,price,cost_price,stock_quantity,image_url,specifications,active,featured)
 SELECT c.target_id,p.name,lower(p.public_sku),p.public_sku,p.public_sku,p.description,0,NULL,0,p.image_path,
 (CASE WHEN jsonb_typeof(p.specifications)='object' THEN p.specifications WHEN jsonb_typeof(p.specifications)='array' THEN jsonb_build_object('technicalSpecifications',p.specifications) ELSE '{}'::jsonb END)
 ||jsonb_build_object('Catalogue reference',p.preview_reference,'Brand',p.brand,'fitment',p.fitment,'price_status','QUOTE_REQUIRED','price_display','Price On Request Due to Stock Availability','review_display_price',p.display_price),
 false,false FROM gw_import_products p JOIN gw_import_categories c ON c.id=p.category_id
 WHERE NOT EXISTS(SELECT 1 FROM public.products l WHERE l.public_sku=p.public_sku);
 GET DIAGNOSTICS added_p=ROW_COUNT;
 IF (SELECT count(*) FROM public.products)<>3726 OR (SELECT count(DISTINCT public_sku) FROM public.products)<>3726 OR EXISTS(SELECT 1 FROM public.products WHERE active IS DISTINCT FROM false OR price<>0 OR coalesce(stock_quantity,0)<>0) THEN RAISE EXCEPTION 'POST_IMPORT_INACTIVE_GATE_FAILED'; END IF;
 IF EXISTS(SELECT 1 FROM gw_existing_ids e LEFT JOIN public.products p USING(public_sku) WHERE p.id IS DISTINCT FROM e.id OR p.category_id IS DISTINCT FROM e.category_id OR p.name IS DISTINCT FROM e.name) THEN RAISE EXCEPTION 'EXISTING_PRODUCT_CHANGED'; END IF;
 IF EXISTS(SELECT 1 FROM gw_import_products s JOIN gw_import_categories c ON c.id=s.category_id LEFT JOIN public.products p USING(public_sku) WHERE p.id IS NULL OR p.category_id IS DISTINCT FROM c.target_id OR p.name IS DISTINCT FROM s.name) THEN RAISE EXCEPTION 'POST_IMPORT_MAPPING_MISMATCH'; END IF;
 RAISE NOTICE 'Inactive catalogue import: categories %, products %; existing records preserved',added_c,added_p;
END $gw_import$;
