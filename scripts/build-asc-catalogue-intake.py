"""Verify pinned ASC batches and stage a customer-safe incremental catalogue."""
import argparse
import hashlib
import io
import json
import re
import subprocess
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

from openpyxl import load_workbook
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PRICE = "Price On Request due to Limited Stock and Availability"
SKU = re.compile(r"GW[A-Z0-9]+-\d{3}")
STOP = re.compile(r"\b(?:discon(?:ti|tinued)?|production\s+(?:has\s+)?stopped|stopped\s+production|no\s+longer\s+(?:available|manufactured|produced)|obsolete|end[\s-]+of[\s-]+life)\b", re.I)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def clean(value):
    return "" if value is None else str(value).strip()


def policy(name):
    return json.loads((ROOT / "catalogue-policies" / f"asc-{name}.json").read_text())


def pinned_archives():
    by_hash = defaultdict(list)
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    paths = {ROOT / Path(entry.decode()) for entry in tracked.split(b"\0") if entry.lower().endswith(b".zip")}
    paths.update(path for path in (ROOT / "suppliers").rglob("*") if path.suffix.lower() == ".zip")
    for path in sorted(paths):
        require(path.is_file() and not path.is_symlink(), f"Missing or unsafe source archive: {path.name}")
        raw = path.read_bytes()
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        by_hash[blob].append(path)
    return by_hash


def read_group(pins, archives, expected, baseline=False):
    books, images = [], {}
    for pin in pins:
        blob = pin.get("gitBlob", pin.get("sha"))
        paths = archives[blob]
        require(len(paths) == 1, f"Expected one canonical archive for {blob}, found {len(paths)}")
        path = paths[0]
        require(path.parent == ROOT / "suppliers" / "ASC", f"Misplaced ASC archive {path.name}")
        require(path.stat().st_size == pin.get("bytes", pin.get("size")), f"Archive size mismatch: {path.name}")
        with zipfile.ZipFile(path) as archive:
            require(archive.testzip() is None, f"Archive CRC failure: {path.name}")
            for entry in archive.infolist():
                member = PurePosixPath(entry.filename)
                require(not member.is_absolute() and ".." not in member.parts and "\\" not in entry.filename,
                        f"Unsafe member in {path.name}")
                if entry.is_dir():
                    continue
                if member.suffix.lower() == ".xlsx":
                    books.append((member.parent, archive.read(entry)))
                if not baseline and member.suffix.lower() == ".png":
                    require(member not in images and entry.file_size < 20_000_000, f"Duplicate or oversized image: {member}")
                    images[member] = archive.read(entry)
    codes, records, used = {}, [], set()
    for folder, content in books:
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            cross = {}
            for row in book["SKU Cross-Reference"].values:
                ref = clean(row[0])
                if not SKU.fullmatch(ref):
                    continue
                require(ref not in codes and clean(row[1]), f"Missing or duplicate reference: {ref}")
                cross[ref] = row
                codes[ref] = clean(row[1]).casefold()
            if baseline:
                continue
            rows = list(book["Store Upload"].values)
            header = next(i for i, row in enumerate(rows) if "Get Wired SKU" in row)
            seen = set()
            for values in rows[header + 1:]:
                row = dict(zip(rows[header], values))
                ref = clean(row["Get Wired SKU"])
                if not ref:
                    continue
                require(ref in cross and ref not in seen, f"Store Upload reference mismatch: {ref}")
                seen.add(ref)
                image = folder / "Images" / f"{ref}.png"
                require(folder / clean(row["Image Path"]) == image and image in images and image not in used,
                        f"Missing, repeated or mismatched photo: {ref}")
                used.add(image)
                require(row["Selling Price"] is None and row["Stock Quantity"] is None and
                        row["Price Display"] == PRICE and row["Availability Status"] == "Confirmation Required",
                        f"Unexpected price or availability claim: {ref}")
                records.append((ref, row, cross[ref], images[image]))
            require(seen == set(cross), "Workbook and cross-reference records differ")
        finally:
            book.close()
    require(len(codes) == expected and (baseline or used == images.keys()), "Source row or image count mismatch")
    return codes, records


def grouped_candidates(archives):
    baseline = policy("verified-baseline")
    baseline_codes, _ = read_group(list(baseline["files"].values()), archives, 2338, baseline=True)
    thermostat = policy("thermostats-verified")
    thermostat_routes = {entry["sourceCategory"]: entry["name"] for entry in thermostat["categoryRouting"]}
    groups = [("Thermostats", thermostat["approvedIntakeArchives"], thermostat["retainedCount"],
               set(thermostat["retainedSkus"]), {})]
    extension = policy("trailer-viscous-w10-intake")
    navigation = policy("d9-coils-renault-suzuki-intake")
    for config in (extension, navigation):
        for name, group in config["stats"].items():
            eligible = set(group["candidateSkuAllowlist"])
            require(len(eligible) == group["eligibleForReview"] and not eligible.intersection(config["excludedOrHeld"]),
                    f"Invalid eligibility policy: {name}")
            groups.append((name, group["packages"], group["source"], eligible, config["canonicalDuplicates"]))
    seat = policy("seat-steering-covers")
    regulator = policy("regulators")
    seat_holds = {f"GWSC-{n:03}" for n in (60, 61, 62, 63, 74, 75, 76, 77, 78, 79, 89, 91, 92, 93, 99, 107)}
    regulator_holds = {f"GWRG-{n:03}" for n in (24, 81, 82, 101, 125, 138, 139, 152, 153, 154, 155)}
    candidates, known, duplicate_groups = [], dict(baseline_codes), []
    for name, config, holds in (("Seat Covers", seat, seat_holds), ("Regulators", regulator, regulator_holds)):
        source = config["source"]
        codes, records = read_group(source["parts"], archives, source["sourceRecords"])
        require(not known.keys() & codes.keys(), f"Source SKU already used: {name}")
        known.update(codes)
        duplicate_groups.extend(config.get("canonicalDuplicates", {}).items())
        for ref, row, cross, image in records:
            if ref in holds or (name == "Regulators" and clean(row["Verification Status"]) != "Verified"):
                continue
            candidates.append((name, ref, row, cross, image))
    for name, pins, count, allowed, duplicates in groups:
        codes, records = read_group(pins, archives, count)
        require(not known.keys() & codes.keys(), f"Source SKU already used: {name}")
        known.update(codes)
        require(allowed <= codes.keys(), f"Missing approved SKUs: {name}")
        duplicate_groups.extend((ref, target) for ref, target in duplicates.items() if ref in codes)
        candidates.extend((name, *row) for row in records if row[0] in allowed)

    candidate_ids = {item[1] for item in candidates}
    for ref, target in duplicate_groups:
        # A canonical identity may live in a separately held source group.
        require(ref not in candidate_ids and (target not in known or known[ref] == known[target]),
                f"Invalid canonical duplicate mapping: {ref}")
    occupied = set(baseline_codes.values())
    seen = set()
    for _, ref, *_ in candidates:
        code = known[ref]
        require(code not in occupied and code not in seen, f"Candidate duplicates a canonical product: {ref}")
        seen.add(code)

    routing_input = [{"catalogueRef": ref, "publicSku": ref} for _, ref, *_ in candidates
                     if any(ref in group["candidateSkuAllowlist"] for group in navigation["stats"].values())]
    route_code = """
import fs from 'node:fs';
import { buildCandidateNavigation } from './scripts/asc-candidate-navigation.mjs';
const {policy, records} = JSON.parse(fs.readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(buildCandidateNavigation(policy, records)));
"""
    result = subprocess.run(["node", "--input-type=module", "-e", route_code], cwd=ROOT,
                            input=json.dumps({"policy": navigation, "records": routing_input}),
                            text=True, capture_output=True, check=True)
    routed = json.loads(result.stdout)
    routes = {row["publicSku"]: row for row in routed["products"]}
    return candidates, routes, routed["collections"], thermostat_routes, extension["metadataCorrections"]


def route_for(name, ref, row, routes, thermostats):
    sub = clean(row["Subcategory"])
    require(sub, f"Missing source category: {ref}")
    if ref in routes:
        route = routes[ref]
        return [route["department"], route["category"], route.get("subcategory")]
    if name == "Seat Covers":
        category = next(entry for entry in policy("seat-steering-covers")["categories"]
                        if entry["firstSku"] <= ref <= entry["lastSku"])
        require(sub in {entry["sourceSubcategory"] for entry in category["subcategories"]},
                f"Unexpected cover category: {ref}")
        return ["Car Care & Accessories", category["name"], sub]
    if name == "Regulators":
        route = next(entry for entry in policy("regulators")["routing"] if entry["sourceSubcategory"] == sub)
        require("status" not in route, f"Regulator category is held: {ref}")
        return [route["department"], route["category"]]
    if name == "Thermostats":
        category = clean(row["Category"])
        require(category in thermostats, f"Unknown thermostat source category: {ref}")
        return ["Engine Spares", thermostats[category], sub]
    if name == "Trailer_And_Towing":
        return ["Trailer & Towing", sub]
    if name == "W10_Windshields":
        return ["Car Care & Accessories", "Exterior Accessories", "Window Wind Deflectors (W10 Range)", sub]
    category = clean(row["Category"])
    if category not in {"Fan Blades", "Viscous Fan Clutches", "Electric Radiator Fans & Motors"}:
        title = clean(row["Product Name"]).casefold()
        if "viscous" in title or "fan clutch" in title:
            category = "Viscous Fan Clutches"
        elif "fan blade" in title:
            category = "Fan Blades"
        else:
            require("fan" in title or "motor" in title, f"Unknown cooling component: {ref}")
            category = "Electric Radiator Fans & Motors"
    return ["Engine Spares", category, sub]


def project(candidate, routes, thermostats, corrections):
    name, ref, row, cross, raw = candidate
    require(not any(STOP.search(clean(value)) for value in [*row.values(), *cross[2:]]),
            f"Discontinued candidate requires a policy correction: {ref}")
    with Image.open(io.BytesIO(raw)) as image:
        require(image.format == "PNG" and image.mode == "RGBA" and image.size == (800, 800),
                f"Invalid product photo: {ref}")
        image.verify()
    supplier = re.escape(clean(cross[1]))
    def public(value):
        value = re.sub(rf"(?<!\w){supplier}(?!\w)", "", clean(value), flags=re.I)
        value = re.sub(r"Accessories Spares Centre(?: \(Pty\) Ltd)?", "", value, flags=re.I)
        return " ".join(value.split()).strip(" ,;")

    correction = corrections.get(ref, {})
    title, description = public(row["Product Name"]), public(row["Product Description"])
    if prefix := correction.get("removeLeadingOCR"):
        title = re.sub(rf"^{re.escape(prefix)}", "", title, flags=re.I)
        description = re.sub(rf"^{re.escape(prefix)}", "", description, flags=re.I)
    if correction.get("removeExtraneousLeadingOCR"):
        pattern = r"^.*?(?=viscous fan clutch|radiator fan)"
        title = re.sub(pattern, "", title, flags=re.I)
        description = re.sub(pattern, "", description, flags=re.I)
    # Keep the original product image and omit unresolved technical metadata from public browsing.
    require(title and description, f"No usable customer text: {ref}")
    specifications = {}
    for key, label in (("dimensionFromDescription", "Dimensions"), ("wattage", "Wattage")):
        if key in correction:
            specifications[label] = correction[key]
    return {"publicSku": ref, "route": [part for part in route_for(name, ref, row, routes, thermostats) if part],
            "title": title, "description": description, "brand": public(row.get("Brand")),
            "specifications": specifications,
            "fitment": {}, "fitmentConfirmationRequired": True, "imageUrl": f"assets/new-parts/{ref}.webp",
            "priceDisplay": PRICE, "availabilityDisplay": "Availability to confirm",
            "warranty": "Product specific warranty"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for customer-safe candidate records and WebP images")
    args = parser.parse_args()
    require(not args.output.exists(), "Use a new output directory")
    archives = pinned_archives()
    candidates, routes, collections, thermostats, corrections = grouped_candidates(archives)
    products = [project(candidate, routes, thermostats, corrections) for candidate in candidates]
    images = {candidate[1]: candidate[-1] for candidate in candidates}
    require(len({hashlib.sha256(raw).digest() for raw in images.values()}) == len(images),
            "Candidate photos contain duplicate image bytes")
    image_dir = args.output / "assets" / "new-parts"
    image_dir.mkdir(parents=True)
    def write_photo(product):
        ref = product["publicSku"]
        with Image.open(io.BytesIO(images[ref])) as image:
            lo, hi = image.getchannel("A").getextrema()
            require(lo == 0 and hi > 0, f"Product photo has invalid alpha: {ref}")
            path = args.output / product["imageUrl"]
            image.save(path, "WEBP", quality=88, method=4)
        with Image.open(path) as image:
            require(image.size == (800, 800), f"Unexpected output photo size: {ref}")
            image.verify()

    with ThreadPoolExecutor(max_workers=6) as executor:
        list(executor.map(write_photo, products))
    (args.output / "asc-candidates.json").write_text(json.dumps({"records": products, "collections": collections},
                                                               ensure_ascii=False))
    print(json.dumps({"candidates": len(products), "departments": Counter(row["route"][0] for row in products),
                      "collections": {name: len(rows) for name, rows in collections.items()}}))


if __name__ == "__main__":
    main()
