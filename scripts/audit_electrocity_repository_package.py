#!/usr/bin/env python3
"""Read-only, exact-path audit of the checked-in Electrocity catalogue and image ZIPs."""
import csv
import hashlib
import json
import zipfile
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path, PurePosixPath
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "suppliers/Electrocity/Auto Electrical Spares"
CSV_PATH = BASE / "Electrocity_Full_Catalogue_GitHub_Upload.csv"
DATA_ZIP = BASE / "Electrocity_Catalogue_Data_GitHub_Upload.zip"
IMAGE_ZIPS = [BASE / f"Electrocity_Images_Part_{i:02d}.zip" for i in range(1, 7)]
OUT = ROOT / "electrocity-package-structural-audit.json"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def norm(value):
    return str(value or "").strip().replace("\\", "/").lstrip("./")

def main():
    report = {
        "supplier": "Electrocity", "status": "HOLD", "csv": {},
        "archives": [], "image_reference_audit": {}, "errors": [],
        "row_image_audit": [], "image_aggregate": {}
    }
    csv_bytes = CSV_PATH.read_bytes()
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    report["csv"] = {
        "rows": len(rows), "columns": len(rows[0]) if rows else 0,
        "sha256": sha(csv_bytes),
        "review_status": dict(Counter(r.get("review_status", "") for r in rows)),
        "image_asset_status": dict(Counter(r.get("image_asset_status", "") for r in rows)),
        "upload_review_flags": dict(Counter(r.get("upload_review_flags", "") for r in rows)),
        "duplicate_public_skus": len([x for x, n in Counter(r.get("public_sku", "").strip() for r in rows).items() if n > 1]),
        "unique_public_skus": len(set(r.get("public_sku", "").strip() for r in rows)),
    }
    index = defaultdict(list)
    basename_index = defaultdict(list)
    image_stats = Counter()
    dimensions = Counter()
    modes = Counter()
    formats = Counter()
    total_image_bytes = 0
    for path in [DATA_ZIP, *IMAGE_ZIPS]:
        if not path.is_file():
            report["errors"].append("Missing archive: " + path.name)
            continue
        raw = path.read_bytes()
        item = {"name": path.name, "bytes": len(raw), "sha256": sha(raw),
                "under_24000000_bytes": len(raw) < 24_000_000,
                "crc": "PASS", "members": 0, "image_members": 0}
        try:
            with zipfile.ZipFile(path) as archive:
                bad = archive.testzip()
                if bad:
                    raise ValueError("CRC failure at " + bad)
                names = [n for n in archive.namelist() if not n.endswith("/")]
                item["members"] = len(names)
                for member in names:
                    if PurePosixPath(member).suffix.lower() not in IMAGE_EXTS:
                        continue
                    data = archive.read(member)
                    key = norm(member).casefold()
                    entry = {"archive": path.name, "member": member, "data": data}
                    index[key].append(entry)
                    basename_index[PurePosixPath(member).name.casefold()].append(entry)
                    item["image_members"] += 1
                    total_image_bytes += len(data)
                    try:
                        with Image.open(BytesIO(data)) as im:
                            im.load()
                            fmt = im.format or "UNKNOWN"
                            alpha = ("A" in im.getbands()) or ("transparency" in im.info)
                            formats[fmt] += 1
                            dimensions[f"{im.width}x{im.height}"] += 1
                            modes[im.mode] += 1
                            image_stats["decoded"] += 1
                            if alpha:
                                image_stats["alpha_or_transparency"] += 1
                            else:
                                image_stats["no_alpha_or_transparency"] += 1
                            if im.size == (800, 800):
                                image_stats["800x800"] += 1
                            else:
                                image_stats["other_dimensions"] += 1
                    except Exception as exc:
                        image_stats["decode_errors"] += 1
                        report["errors"].append(f"Image decode failed: {path.name}:{member}: {exc}")
        except Exception as exc:
            item["crc"] = "FAIL"
            report["errors"].append(path.name + ": " + str(exc))
        report["archives"].append(item)

    exact = basename_only = missing = ambiguous = 0
    mismatches = []
    for row in rows:
        sku = row.get("public_sku", "").strip()
        image_path = norm(row.get("image_path", ""))
        image_filename = norm(row.get("image_filename", ""))
        candidates = []
        chosen_field = ""
        for field, value in (("image_path", image_path), ("image_filename", image_filename)):
            if value:
                candidates.append((field, value))
        hits = []
        for field, value in candidates:
            if index.get(value.casefold()):
                hits = index[value.casefold()]
                chosen_field = field
                break
        match_type = "exact_path"
        if not hits and candidates:
            fallback = basename_index.get(PurePosixPath(candidates[0][1]).name.casefold(), [])
            if len(fallback) == 1:
                hits = fallback
                match_type = "basename_only_not_confirmed"
                chosen_field = candidates[0][0]
            elif len(fallback) > 1:
                hits = fallback
                match_type = "ambiguous_basename"
                chosen_field = candidates[0][0]
        if len(hits) > 1:
            ambiguous += 1
            state = "AMBIGUOUS"
        elif not hits:
            missing += 1
            state = "MISSING"
        elif match_type == "exact_path":
            exact += 1
            state = "EXACT_PATH_MATCH"
        else:
            basename_only += 1
            state = "BASENAME_ONLY_REVIEW"
        item = {
            "sku": sku, "image_path": image_path, "image_filename": image_filename,
            "csv_image_asset_status": row.get("image_asset_status", ""),
            "csv_upload_review_flags": row.get("upload_review_flags", ""),
            "match_status": state, "match_type": match_type,
            "matched_field": chosen_field,
        }
        if len(hits) == 1:
            hit = hits[0]
            item.update({"archive": hit["archive"], "archive_member": hit["member"],
                         "image_sha256": sha(hit["data"]), "image_bytes": len(hit["data"])})
            try:
                with Image.open(BytesIO(hit["data"])) as im:
                    im.load()
                    alpha = ("A" in im.getbands()) or ("transparency" in im.info)
                    item.update({"format": im.format, "width": im.width, "height": im.height,
                                 "mode": im.mode, "has_alpha_or_transparency": alpha,
                                 "meets_800x800_transparent_png": im.format == "PNG" and im.size == (800, 800) and alpha})
            except Exception as exc:
                item["decode_error"] = str(exc)
        claimed_missing = "NOT_PRESENT" in row.get("image_asset_status", "").upper() or "NOT_PRESENT" in row.get("upload_review_flags", "").upper()
        if claimed_missing and state == "EXACT_PATH_MATCH":
            item["csv_archive_status_conflict"] = True
            mismatches.append(sku)
        report["row_image_audit"].append(item)

    report["image_reference_audit"] = {
        "csv_rows": len(rows), "exact_full_path_matches": exact,
        "basename_only_candidates_not_confirmed": basename_only,
        "missing": missing, "ambiguous": ambiguous,
        "csv_status_conflicts": len(mismatches),
        "csv_status_conflict_skus": mismatches,
        "rows_with_exact_image_match_and_800x800_transparent_png": sum(
            1 for x in report["row_image_audit"] if x.get("match_status") == "EXACT_PATH_MATCH" and x.get("meets_800x800_transparent_png")
        )
    }
    report["image_aggregate"] = {
        "total_image_members": sum(a["image_members"] for a in report["archives"]),
        "decoded": image_stats["decoded"], "decode_errors": image_stats["decode_errors"],
        "alpha_or_transparency": image_stats["alpha_or_transparency"],
        "no_alpha_or_transparency": image_stats["no_alpha_or_transparency"],
        "800x800": image_stats["800x800"], "other_dimensions": image_stats["other_dimensions"],
        "formats": dict(formats), "modes": dict(modes), "dimensions": dict(dimensions),
        "total_image_bytes": total_image_bytes
    }
    report["status"] = "STRUCTURAL_REVIEW_ONLY" if not report["errors"] else "REJECTED"
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = {k: v for k, v in report.items() if k != "row_image_audit"}
    summary["row_image_audit_rows"] = len(report["row_image_audit"])
    print(json.dumps(summary, indent=2))
    if report["errors"]:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
