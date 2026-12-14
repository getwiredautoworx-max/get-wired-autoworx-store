"""Withhold six packaging-only A10 listings from the exact stocked review release."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import zipfile


BASELINE = "9f6f47eea387367e67ad1908b9c07b2caf8698c2"
ARCHIVE = "Get-Wired-AutoWorx-Axxess-full-store.zip"
PARTS = "assets/new-parts-review.json"
AUDIO = "assets/audio-catalogue-primary-preview.json"
QUOTES = "assets/gw-quotation-catalogue.json"
ENTRY = "assets/quotation-entry.js"
QUOTE_UI = "assets/quotation-ui.js"
TREE = "assets/category-tree.json"
HOME = "index-new.html"
MARKER = "qa-build-result.json"
HOLDS = {"GWST-017", "GWST-023", "GWST-056", "GWST-094", "GWST-110", "GWST-113"}
BASE_PARTS, BASE_AUDIO, BASE_TOTAL = 4509, 619, 5128
PART_COUNT = BASE_PARTS - len(HOLDS)
TOTAL = PART_COUNT + BASE_AUDIO


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def js_json(value):
    return dump(value).replace("<", r"\u003c").replace("\u2028", r"\u2028").replace("\u2029", r"\u2029")


def replace_once(text, source, dest):
    require(text.count(source) == 1, f"Unexpected release markup: {source}")
    return text.replace(source, dest, 1)


def by_key(rows, key, count):
    indexed = {row[key]: row for row in rows}
    require(len(rows) == len(indexed) == count, f"Unexpected count or duplicate {key}")
    return indexed


def update_basket(text, canonical):
    text = replace_once(text, "known.size!==5128 || catalogue.length!==5128",
                        f"known.size!=={TOTAL} || catalogue.length!=={TOTAL}")
    anchor = "if(!isOwner){\n const incoming="
    reconciliation = """if(!isOwner){
 const withheld=new Set(WITHHELD);
 const stored=JSON.parse(storage.getItem(basketKey)||'[]');
 if(Array.isArray(stored)){
  const retained=stored.filter(line=>!withheld.has(line?.public_sku));
  if(retained.length!==stored.length){
   setBasket(cleanBasket(retained,known));
   invalidate();
  }
 }
 const incoming=""".replace("WITHHELD", js_json(sorted(canonical)))
    return replace_once(text, anchor, reconciliation)


def update_categories(categories, old_parts, parts, image_paths):
    old_counts = Counter(row["categoryId"] for row in old_parts)
    counts = Counter(row["categoryId"] for row in parts)
    by_id = by_key(categories, "id", len(categories))
    require(all(cid in by_id and by_id[cid]["active"] and by_id[cid]["direct_active_products"] == count
                for cid, count in old_counts.items()), "Baseline category counts differ from parts")
    for cid in old_counts:
        by_id[cid]["direct_active_products"] = counts[cid]

    replacement_art = {}
    for row in parts:
        current_id = row["categoryId"]
        seen = set()
        while current_id is not None:
            require(current_id in by_id and current_id not in seen, "Invalid category ancestor chain")
            seen.add(current_id)
            replacement_art.setdefault(current_id, row["imageUrl"])
            current_id = by_id[current_id].get("parent_id")
    for row in categories:
        if row.get("imageUrl") in image_paths:
            if row["id"] in replacement_art:
                row["imageUrl"] = replacement_art[row["id"]]
            else:
                row.pop("imageUrl")


def prepare(archive):
    old_parts_payload = json.loads(archive.read(PARTS))
    old_parts = old_parts_payload["records"]
    by_ref = by_key(old_parts, "publicSku", BASE_PARTS)
    require(HOLDS <= by_ref.keys(), "Exact held references are not all in the preview")
    parts = [row for row in old_parts if row["publicSku"] not in HOLDS]
    quote_rows = json.loads(archive.read(QUOTES))
    quotes = by_key(quote_rows, "public_sku", BASE_TOTAL)
    by_quote_ref = by_key(quote_rows, "reference", BASE_TOTAL)
    audio = json.loads(archive.read(AUDIO))["records"]
    require(len(audio) == BASE_AUDIO, "Unexpected audio listing count")

    entry = archive.read(ENTRY).decode()
    match = re.search(r"const map=(\{.*?\});const known=", entry, flags=re.S)
    require(match is not None, "Unexpected quotation entry map")
    mapping = json.loads(match[1])
    require(len(mapping) == BASE_TOTAL and set(mapping) == set(by_quote_ref) and
            all(mapping[row["reference"]] == row["public_sku"] for row in quotes.values()),
            "Baseline quotation identities disagree")
    held = {
        ref: {"path": by_ref[ref]["imageUrl"], "canonical": mapping[ref]}
        for ref in sorted(HOLDS)
    }
    canonical = {row["canonical"] for row in held.values()}
    require(all(re.fullmatch(r"GW-[0-9A-F]{8}", sku) for sku in canonical),
            "Unexpected canonical SKU")
    require(len(canonical) == len(HOLDS), "Held canonical identities are not unique")
    removed_files = {row["path"] for row in held.values()}
    require(len(removed_files) == len(HOLDS) and
            all(row["path"] == f"assets/new-parts/{ref}.webp" for ref, row in held.items()) and
            removed_files <= set(archive.namelist()), "Unexpected A10 image paths")
    require(not removed_files.intersection(row["imageUrl"] for row in parts) and
            not removed_files.intersection(row.get("imageUrl") for row in audio),
            "Held image path is shared by a retained listing")

    taxonomy = json.loads(archive.read(TREE))
    old_categories = taxonomy["categories"]
    home = archive.read(HOME).decode()
    start = home.index("let products=[],categories=") + len("let products=[],categories=")
    end = home.index(",cart=", start)
    require(json.loads(home[start:end]) == old_categories, "Embedded taxonomy differs from category snapshot")
    update_categories(old_categories, old_parts, parts, removed_files)

    parts_payload = {**old_parts_payload, "records": parts}
    kept_quotes = [row for row in quote_rows if row["public_sku"] not in canonical]
    kept_map = {ref: sku for ref, sku in mapping.items() if ref not in HOLDS}
    require(len(parts) == PART_COUNT and len(kept_quotes) == len(kept_map) == TOTAL,
            "Incomplete hold filtering")
    require(set(kept_map.values()) == {row["public_sku"] for row in kept_quotes},
            "Filtered quote catalogue and map differ")
    home = home[:start] + js_json(old_categories) + home[end:]
    home = replace_once(home, "data.records.length!==4509", f"data.records.length!=={PART_COUNT}")
    entry = entry[:match.start(1)] + js_json(kept_map) + entry[match.end(1):]
    frames = {
        PARTS: dump(parts_payload),
        QUOTES: dump(kept_quotes),
        ENTRY: entry,
        QUOTE_UI: update_basket(archive.read(QUOTE_UI).decode(), canonical),
        HOME: home,
        TREE: dump(taxonomy),
    }
    basket_page = "quotation-basket.html"
    basket = archive.read(basket_page).decode()
    old_label = f"Search {BASE_TOTAL:,} reviewed products"
    if old_label in basket:
        frames[basket_page] = replace_once(basket, old_label, f"Search {TOTAL:,} reviewed products")
    return frames, held


def apply(baseline, output, commit):
    require(re.fullmatch(r"[0-9a-f]{40}", commit), "Invalid release commit")
    manifest = json.loads((baseline / "release-manifest.json").read_text())
    require(manifest["preview_only"] is True and manifest["commit"] == BASELINE and
            (manifest["products"], manifest["asc"], manifest["audio"]) ==
            (BASE_TOTAL, BASE_PARTS, BASE_AUDIO), "Wrong baseline release manifest")
    source = baseline / ARCHIVE
    with source.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == manifest["zip_sha256"],
                "Wrong baseline release archive")
    with zipfile.ZipFile(source) as archive:
        entries = archive.namelist()
        require(len(entries) == len(set(entries)) and set(entries) == set(manifest["files"]),
                "Release archive entries differ")
        frames, held = prepare(archive)
        marker = json.loads(archive.read(MARKER))
        require(marker["commit"] == BASELINE and marker["dec12_expansion"]["total"] == BASE_TOTAL and
                marker["new_parts"]["review_records"] == BASE_PARTS and
                marker["quote_review"]["canonical_products"] == BASE_TOTAL,
                "Baseline release marker differs")
        marker["commit"] = commit
        marker["new_parts"].update(review_records=PART_COUNT, total_native_products=TOTAL,
                                   catalogue_sha256=sha(frames[PARTS].encode()))
        marker["quote_review"]["canonical_products"] = TOTAL
        for key in ("reference_shell", "category_recovery"):
            if key in marker:
                marker[key]["products"] = TOTAL
        marker["dec12_expansion"]["total"] = TOTAL
        marker["ordered_a10_packaging_holds"] = {
            "source_commit": BASELINE,
            "baseline_total": BASE_TOTAL,
            "held": sorted(held),
        }
        promotions = sum(row.get("promotion") == "Festive Opening Deals"
                         for row in json.loads(frames[PARTS])["records"])
        marker["dec12_expansion"]["festive_preserved"] = promotions
        if "festive_opening_deals" in marker:
            marker["festive_opening_deals"]["count"] = promotions
        frames[MARKER] = dump(marker)

        removed = {row["path"] for row in held.values()}
        tokens = [value.encode() for value in sorted(removed)]
        output.mkdir()
        for name, checksum in manifest["files"].items():
            relative = PurePosixPath(name)
            require(not relative.is_absolute() and ".." not in relative.parts and "\\" not in name,
                    "Unsafe release asset path")
            raw = archive.read(name)
            require(sha(raw) == checksum, f"Baseline asset differs: {name}")
            if name == ".htaccess" or name in removed:
                continue
            data = frames[name].encode() if name in frames else raw
            if relative.suffix in {".html", ".js", ".css", ".json"}:
                require(not any(token in data for token in tokens), f"Released file retains held photo: {name}")
            target = output / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)

    review = {
        "commit": commit,
        "baseline_commit": BASELINE,
        "products": TOTAL,
        "asc": PART_COUNT,
        "audio": BASE_AUDIO,
        "promotions": promotions,
        "held": held,
    }
    Path("stocked-a10-packaging-review.json").write_text(json.dumps(review, indent=2) + "\n")
    print("STOCKED_A10_PACKAGING_HOLDS", json.dumps(review), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("commit")
    args = parser.parse_args()
    apply(args.baseline, args.output, args.commit)
