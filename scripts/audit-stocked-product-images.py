"""Inventory product photographs in a pinned non-production Axxess release.

The register reports machine observations and outstanding source review.
It never assigns photographic approval from pixel measurements alone.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import warnings
import zipfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from PIL import Image, ImageChops

PARTS = "assets/new-parts-review.json"
AUDIO = "assets/audio-catalogue-primary-preview.json"
QUOTES = "assets/gw-quotation-catalogue.json"
ARCHIVE = "Get-Wired-AutoWorx-Axxess-full-store.zip"
Image.MAX_IMAGE_PIXELS = 25_000_000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def asset_name(value):
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment:
        return None
    name = value.removeprefix("/")
    path = PurePosixPath(name)
    if "\\" in name or path.is_absolute() or ".." in path.parts or not name.startswith("assets/"):
        return None
    return name


def inspect_photo(raw):
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(raw)) as image:
            image.verify()
        with Image.open(io.BytesIO(raw)) as image:
            image.load()
            fmt, width, height = image.format, image.width, image.height
            require(fmt in {"PNG", "JPEG", "WEBP", "GIF"} and getattr(image, "n_frames", 1) == 1,
                    "Unsupported format or multiple image frames")
            rgba = image.convert("RGBA")
            alpha = rgba.getchannel("A")
            alpha_low, alpha_high = alpha.getextrema()
            thumbnail = rgba.copy()
            thumbnail.thumbnail((192, 192), Image.Resampling.LANCZOS)
            white = Image.new("RGBA", thumbnail.size, (255, 255, 255, 255))
            composite = Image.alpha_composite(white, thumbnail).convert("L")
            foreground = ImageChops.invert(composite).point(lambda diff: 255 if diff >= 22 else 0)
            bbox = foreground.getbbox()
            flags = []
            occupancy = None
            if bbox:
                left, top, right, bottom = bbox
                w, h = thumbnail.size
                occupancy = round(max((right - left) / w, (bottom - top) / h), 3)
                if min(left, top, w - right, h - bottom) <= 2:
                    flags.append("foreground-near-canvas-edge")
                if occupancy < 0.65:
                    flags.append("small-foreground")
                if occupancy > 0.96:
                    flags.append("foreground-fills-canvas")
            else:
                flags.append("blank-or-low-contrast")
            if min(width, height) < 256:
                flags.append("small-file-dimensions")
            if alpha_high == 0:
                flags.append("fully-transparent")
            return {"width": width, "height": height, "format": fmt, "alpha_min": alpha_low,
                    "alpha_max": alpha_high, "foreground_span": occupancy,
                    "flags": flags, "image_sha256": digest(raw)}


def audit(release, output, expected):
    manifest = json.loads((release / "release-manifest.json").read_text())
    require(manifest["preview_only"] is True and manifest["commit"] == expected, "Wrong preview provenance")
    package = release / ARCHIVE
    with package.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == manifest["zip_sha256"],
                "Package SHA-256 differs")
    catalogue = []
    metrics = {}
    with zipfile.ZipFile(package) as archive:
        entries = archive.namelist()
        require(len(entries) == len(set(entries)) and set(entries) == set(manifest["files"]),
                "Package entries differ from the manifest")

        def read(name):
            raw = archive.read(name)
            require(digest(raw) == manifest["files"][name], "Manifest checksum mismatch for " + name)
            return raw

        parts = json.loads(read(PARTS))["records"]
        audio = json.loads(read(AUDIO))["records"]
        quotes = json.loads(read(QUOTES))
        marker = json.loads(read("qa-build-result.json"))
        product_map = {row["reference"]: row["public_sku"] for row in quotes}
        require(len(parts) == manifest["asc"] and len(audio) == manifest["audio"] and
                len(parts) + len(audio) == len(quotes) == len(product_map) == manifest["products"],
                "Catalogue identity or count disagreement")
        require(marker["commit"] == expected, "Build marker disagrees with release")
        for family, rows in (("ASC", parts), ("Audio", audio)):
            for row in rows:
                reference = row["publicSku"] if family == "ASC" else row["brand"] + ":" + row["modelNumber"]
                sku = product_map[reference]
                require(re.fullmatch(r"GW-[0-9A-F]{8}", sku), "Malformed public SKU")
                raw_url = row.get("imageUrl") or ""
                name = asset_name(raw_url)
                if name is None or name not in manifest["files"]:
                    flags = ["remote-image-reference" if urlsplit(raw_url).scheme == "https" else "missing-local-photo"]
                    photo = {"flags": flags}
                else:
                    if name not in metrics:
                        raw = read(name)
                        try:
                            metrics[name] = inspect_photo(raw)
                        except (OSError, ValueError, Image.DecompressionBombWarning, Image.DecompressionBombError):
                            metrics[name] = {"flags": ["invalid-image"], "image_sha256": digest(raw)}
                    photo = metrics[name]
                    flags = list(photo["flags"])
                blocking = {"invalid-image", "missing-local-photo", "fully-transparent"}
                catalogue.append({"public_sku": sku, "catalogue_reference": reference, "family": family,
                                  "category": row.get("category", ""), "image_path": name or "",
                                  **photo, "flags": flags,
                                  "status": "WITHHOLD" if blocking.intersection(flags) else "SOURCE REQUIRED",
                                  "reason": "Image failure requires review" if blocking.intersection(flags) else
                                  "Original source and product-specific visual verification pending"})
        require(len({row["public_sku"] for row in catalogue}) == len(catalogue), "Public SKU collision")

    groups = defaultdict(list)
    for row in catalogue:
        if row.get("image_sha256"):
            groups[row["image_sha256"]].append(row)
    for matches in groups.values():
        if len(matches) > 1:
            for row in matches:
                row["flags"].append("exact-shared-image-review")
    summarize = lambda values: dict(sorted(Counter(values).items()))
    summary = {"commit": expected, "products": len(catalogue),
               "promotional": sum(row.get("promotion") == "Festive Opening Deals" for row in parts),
               "families": summarize(row["family"] for row in catalogue),
               "local_image_members": len(metrics),
               "statuses": summarize(row["status"] for row in catalogue),
               "flags": summarize(flag for row in catalogue for flag in row["flags"]),
               "exact_shared_image_groups": sum(len(matches) > 1 for matches in groups.values()),
               "source_verified": 0, "photographs_approved": 0}
    output.mkdir(parents=True, exist_ok=True)
    (output / "image-audit-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    with (output / "product-image-register.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["public_sku", "catalogue_reference", "family", "category",
            "image_path", "image_sha256", "width", "height", "format", "alpha_min", "alpha_max",
            "foreground_span", "flags", "status", "reason"])
        writer.writeheader()
        for row in catalogue:
            writer.writerow({**row, "flags": "|".join(row["flags"])})
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    print("IMAGE_AUDIT", json.dumps(audit(args.release, args.output, args.commit)))


if __name__ == "__main__":
    main()
