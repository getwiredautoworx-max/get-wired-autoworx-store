-- Review candidate for catalogue-policies/marine-hardware-category-routing.json.
-- Apply in a PostgreSQL staging database before coordinating the hosted preview.
BEGIN;

LOCK TABLE public.categories IN SHARE ROW EXCLUSIVE MODE;
LOCK TABLE public.products IN SHARE MODE;

DO $routing$
DECLARE
  marine_id constant uuid := 'a8f3f8f1-d931-5286-b3cb-de5e281cf7c6';
  hardware_id constant uuid := 'cbc0a7c9-8343-5182-8fa5-87e29623a60f';
  valid_categories integer;
  affected_products integer;
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM public.categories
    WHERE id = marine_id AND parent_id IS NULL AND name = 'Marine'
  ) OR NOT EXISTS (
    SELECT 1 FROM public.categories
    WHERE id = hardware_id AND parent_id IS NULL AND name = 'Hardware & Fasteners'
  ) THEN
    RAISE EXCEPTION 'Expected Marine and Hardware & Fasteners roots were not found';
  END IF;

  WITH expected(id, name, product_count) AS (
    VALUES
      ('ef89dbae-8506-5908-bde2-ee7f0d4c1f11'::uuid, 'Hinges', 51),
      ('91882742-1608-5ab1-95a2-26abd9d9d069'::uuid, 'Eye Fittings & U-Bolts', 36),
      ('a688d91d-e9d7-5222-9a0b-54e2e4e0782a'::uuid, 'Snap Hooks & Clips', 1),
      ('9db0a432-8e96-59a6-af9d-d87df8ece8a9'::uuid, 'Hose Clamps', 16)
  )
  SELECT count(*), coalesce(sum(expected.product_count), 0)
  INTO valid_categories, affected_products
  FROM expected
  JOIN public.categories AS category USING (id, name)
  WHERE category.parent_id IN (hardware_id, marine_id)
    AND NOT EXISTS (SELECT 1 FROM public.categories WHERE parent_id = category.id)
    AND expected.product_count = (
      SELECT count(*) FROM public.products WHERE category_id = category.id
    );

  IF valid_categories <> 4 OR affected_products <> 104 THEN
    RAISE EXCEPTION 'Marine scope drift: matched % categories and % products', valid_categories, affected_products;
  END IF;

  UPDATE public.categories
  SET parent_id = marine_id
  WHERE parent_id = hardware_id AND id IN (
    'ef89dbae-8506-5908-bde2-ee7f0d4c1f11',
    '91882742-1608-5ab1-95a2-26abd9d9d069',
    'a688d91d-e9d7-5222-9a0b-54e2e4e0782a',
    '9db0a432-8e96-59a6-af9d-d87df8ece8a9'
  );
END;
$routing$;

COMMIT;
