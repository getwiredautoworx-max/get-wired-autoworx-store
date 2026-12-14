"""Replace source-verified Aerials photographs in the exact review release."""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path, PurePosixPath

from PIL import Image

PHOTO_SET = {"GWCA-042", "GWCA-066"}
CATALOGUE = "assets/new-parts-review.json"
ARCHIVE = "Get-Wired-AutoWorx-Axxess-full-store.zip"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def apply(baseline, output, commit, baseline_commit, photos):
    manifest = json.loads((baseline / "release-manifest.json").read_text())
    require(manifest["preview_only"] is True and manifest["commit"] == baseline_commit and
            (manifest["products"], manifest["asc"], manifest["audio"]) == (5122, 4503, 619),
            "Wrong stocked preview manifest")
    source = baseline / ARCHIVE
    with source.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == manifest["zip_sha256"],
                "Wrong stocked preview archive")
    photo_set = {path.stem for path in photos.glob("*.webp")}
    require(photo_set == PHOTO_SET, "Expected exactly the two reviewed Aerials photos")
    output.mkdir()
    with zipfile.ZipFile(source) as archive:
        entries = archive.namelist()
        require(len(entries) == len(set(entries)) and set(entries) == set(manifest["files"]),
                "Release archive entries differ")
        rows = json.loads(archive.read(CATALOGUE))["records"]
        audio = json.loads(archive.read("assets/audio-catalogue-primary-preview.json"))["records"]
        require(len(rows) == len({row["publicSku"] for row in rows}) == 4503 and len(audio) == 619,
                "Unexpected baseline catalogue counts")
        edits = {row["imageUrl"]: row["publicSku"] for row in rows if row["publicSku"] in photo_set}
        require(len(edits) == len(photo_set) and set(edits.values()) == photo_set, "Missing or conflicting product mapping")
        require(all(sum(row["imageUrl"] == name for row in rows) == 1 for name in edits),
                "Image path is shared by another listing")
        require(not set(edits).intersection(row.get("imageUrl") for row in audio),
                "Image path is shared by an audio listing")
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
                require(correction.is_file() and not correction.is_symlink(), f"Unsafe replacement file: {ref}")
                with Image.open(correction) as im:
                    im.load()
                    require(im.format == "WEBP" and im.size == (800, 800) and im.mode == "RGB" and
                            im.getpixel((0, 0)) == (255, 255, 255), f"Wrong correction format: {ref}")
                data = correction.read_bytes()
                require(digest(data) != checksum, f"Expected a distinct source re-extraction: {ref}")
                changed[ref] = {"path": name, "before": checksum, "after": digest(data)}
            elif name == "qa-build-result.json":
                marker = json.loads(data)
                require(marker["commit"] == baseline_commit and marker["dec12_expansion"]["total"] == 5122 and
                        marker["ordered_a10_packaging_holds"]["held"] ==
                        ["GWST-017", "GWST-023", "GWST-056", "GWST-094", "GWST-110", "GWST-113"],
                        "Wrong deployed marker")
                marker["commit"] = commit
                marker["ordered_aerials_image_review"] = {"source_commit": baseline_commit, "replaced": sorted(photo_set)}
                data = json.dumps(marker, separators=(",", ":")).encode()
            if name != ".htaccess":
                target = output / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
    require(set(changed) == photo_set, "Incomplete image replacement")
    result = {"commit": commit, "products": 5122, "photos": changed}
    Path("stocked-photo-corrections.json").write_text(json.dumps(result, indent=2) + "\n")
    print("STOCKED_PHOTO_CORRECTIONS", json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("commit")
    parser.add_argument("baseline_commit")
    parser.add_argument("photos", type=Path)
    arguments = parser.parse_args()
    require(re.fullmatch(r"[0-9a-f]{40}", arguments.commit), "Invalid commit")
    require(re.fullmatch(r"[0-9a-f]{40}", arguments.baseline_commit), "Invalid baseline commit")
    apply(arguments.baseline, arguments.output, arguments.commit, arguments.baseline_commit, arguments.photos)
