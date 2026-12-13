"""Replace the four source-verified ignition coil photos in the exact review release."""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path, PurePosixPath

from PIL import Image

SOURCE_COMMIT = "b4b476b1382d6f1b193c6206d95243be33c739c4"
PHOTO_SET = {"GWCS-025", "GWCS-026", "GWCS-029", "GWCS-030"}
CATALOGUE = "assets/new-parts-review.json"
ARCHIVE = "Get-Wired-AutoWorx-Axxess-full-store.zip"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def apply(baseline, output, commit):
    manifest = json.loads((baseline / "release-manifest.json").read_text())
    require(manifest["preview_only"] is True and manifest["commit"] == SOURCE_COMMIT and
            (manifest["products"], manifest["asc"], manifest["audio"]) == (5128, 4509, 619),
            "Wrong stocked preview manifest")
    source = baseline / ARCHIVE
    with source.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == manifest["zip_sha256"],
                "Wrong stocked preview archive")
    photos = Path("assets/catalogue-photo-corrections")
    output.mkdir()
    with zipfile.ZipFile(source) as archive:
        entries = archive.namelist()
        require(len(entries) == len(set(entries)) and set(entries) == set(manifest["files"]),
                "Release archive entries differ")
        rows = json.loads(archive.read(CATALOGUE))["records"]
        edits = {row["imageUrl"]: row["publicSku"] for row in rows if row["publicSku"] in PHOTO_SET}
        require(len(edits) == 4 and set(edits.values()) == PHOTO_SET, "Missing or conflicting product mapping")
        require(all(sum(row["imageUrl"] == name for row in rows) == 1 for name in edits),
                "Image path is shared by another listing")
        changed = {}
        for name, checksum in manifest["files"].items():
            relative = PurePosixPath(name)
            require(not relative.is_absolute() and ".." not in relative.parts and "\\" not in name,
                    "Unsafe release asset path")
            data = archive.read(name)
            require(digest(data) == checksum, f"Baseline asset differs: {name}")
            if name in edits:
                ref = edits[name]
                require(name == f"assets/new-parts/{ref}.webp", f"Unexpected mapped photo path: {ref}")
                correction = photos / f"{ref}.webp"
                with Image.open(correction) as im:
                    im.load()
                    require(im.format == "WEBP" and im.size == (800, 800) and im.mode == "RGB" and
                            im.getpixel((0, 0)) == (255, 255, 255), f"Wrong correction format: {ref}")
                data = correction.read_bytes()
                require(digest(data) != checksum, f"Expected a distinct source re-extraction: {ref}")
                changed[ref] = {"path": name, "before": checksum, "after": digest(data)}
            elif name == "index-new.html":
                page = data.decode()
                require(page.count("</head>") == 1, "Unexpected storefront markup")
                style = """<style id="verified-stocked-photo-frames">
html body #detailContent .detailImg{background:#fff!important}
html body #detailContent .detailImg img{object-fit:contain!important;object-position:center!important}
</style>"""
                data = page.replace("</head>", style + "</head>").encode()
            elif name == "qa-build-result.json":
                marker = json.loads(data)
                require(marker["commit"] == SOURCE_COMMIT and marker["dec12_expansion"]["total"] == 5128,
                        "Wrong deployed marker")
                marker["commit"] = commit
                marker["image_recovery"] = {"source_commit": SOURCE_COMMIT, "replaced": sorted(PHOTO_SET)}
                data = json.dumps(marker, separators=(",", ":")).encode()
            if name != ".htaccess":
                target = output / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
    require(set(changed) == PHOTO_SET, "Incomplete image replacement")
    result = {"commit": commit, "products": 5128, "photos": changed}
    Path("stocked-photo-corrections.json").write_text(json.dumps(result, indent=2) + "\n")
    print("STOCKED_PHOTO_CORRECTIONS", json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("commit")
    arguments = parser.parse_args()
    require(re.fullmatch(r"[0-9a-f]{40}", arguments.commit), "Invalid commit")
    apply(arguments.baseline, arguments.output, arguments.commit)
