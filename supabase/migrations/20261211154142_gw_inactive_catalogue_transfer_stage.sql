CREATE TABLE gw_private.catalogue_transfer_parts_20261211 (
 part_name text PRIMARY KEY CHECK (part_name='categories.json' OR part_name ~ '^products-[0-9]{2}\.json$'),
 payload_md5 text NOT NULL CHECK(payload_md5 ~ '^[a-f0-9]{32}$'),
 source_sha256 text NOT NULL CHECK(source_sha256='168bf9229175370ac33d601170058fba2a79fa98a84c079723b6d90aa722a340'),
 payload text NOT NULL CHECK(md5(payload)=payload_md5),
 record_count integer NOT NULL CHECK(record_count>0),
 CHECK(jsonb_typeof(payload::jsonb)='array' AND jsonb_array_length(payload::jsonb)=record_count)
);
ALTER TABLE gw_private.catalogue_transfer_parts_20261211 ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON gw_private.catalogue_transfer_parts_20261211 FROM PUBLIC,anon,authenticated,service_role;
GRANT SELECT ON gw_private.catalogue_transfer_parts_20261211 TO service_role;
CREATE POLICY catalogue_transfer_server_read ON gw_private.catalogue_transfer_parts_20261211 FOR SELECT TO service_role USING (true);
COMMENT ON TABLE gw_private.catalogue_transfer_parts_20261211 IS 'Reviewed non-purchasable catalogue import evidence; no customer data, supplier costs, live stock or payment activation.';
