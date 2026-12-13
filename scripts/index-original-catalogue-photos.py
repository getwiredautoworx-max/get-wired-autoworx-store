"""Index original supplier PDF photos for private, manual source comparison."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import pymupdf


def extract_resource(pdf, xref, mask, base):
    source = pdf.extract_image(xref)
    if not source:
        raise ValueError("Image resource unavailable")
    original = base.with_suffix("." + source["ext"].lower())
    original.write_bytes(source["image"])
    if not mask:
        return original, "", "EXTRACTED"
    color = pymupdf.Pixmap(pdf, xref)
    alpha = pymupdf.Pixmap(pdf, mask)
    if color.alpha:
        color = pymupdf.Pixmap(color, 0)
    if color.colorspace and color.colorspace.n > 3:
        color = pymupdf.Pixmap(pymupdf.csRGB, color)
    if (color.width, color.height) != (alpha.width, alpha.height) or alpha.n != 1:
        return original, "", "Original raster retained; mask requires page-render review"
    merged = pymupdf.Pixmap(color, alpha)
    combined = base.with_name(base.name + "-masked").with_suffix(".png")
    merged.save(combined)
    return original, combined, "EXTRACTED"


def index_sources(source, output):
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    books = []
    for path in sorted(source.glob("*.pdf")):
        with path.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        location = output / "rasters" / checksum[:16]
        location.mkdir(parents=True)
        file_rows = 0
        extracted = {}
        with pymupdf.open(path) as pdf:
            for physical_page, page in enumerate(pdf, 1):
                rendered = page.get_image_info(xrefs=True)
                masks = {xref: mask for xref, mask, *_ in page.get_images(full=True)}
                for image in rendered:
                    xref = image["xref"]
                    mask = masks.get(xref, 0)
                    key = (xref, mask)
                    if xref and key not in extracted:
                        try:
                            raw, masked, state = extract_resource(pdf, xref, mask, location / f"xref-{xref}-{mask}")
                            extracted[key] = (raw.relative_to(output), masked.relative_to(output) if masked else "",
                                              state)
                        except (OSError, RuntimeError, ValueError, pymupdf.mupdf.FzErrorBase) as error:
                            extracted[key] = ("", "", type(error).__name__ + " — compare page render")
                    asset, combined, status = extracted.get(key, ("", "", "INLINE — compare page render"))
                    rows.append({
                        "source_pdf": path.name, "source_sha256": checksum, "physical_page": physical_page,
                        "xref": xref, "mask_xref": mask, "width": image["width"], "height": image["height"],
                        "page_bbox_points": " ".join(str(round(v, 2)) for v in image["bbox"]),
                        "embedded_original": asset, "original_with_pdf_mask": combined, "extraction_status": status,
                    })
                    file_rows += 1
            books.append({"name": path.name, "sha256": checksum, "physical_pages": len(pdf),
                          "image_occurrences": file_rows, "resource_extraction_attempts": len(extracted)})
    if not rows:
        raise ValueError("No rendered image occurrences found")
    with (output / "private-source-image-index.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output / "private-source-summary.json").write_text(json.dumps(books, indent=2) + "\n")
    print(f"SOURCE_IMAGE_INDEX PDFs={len(books)} pages={sum(r['physical_pages'] for r in books)} "
          f"image_occurrences={len(rows)} extracted={sum(r['extraction_status']=='EXTRACTED' for r in rows)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf_directory", type=Path)
    parser.add_argument("private_output", type=Path)
    args = parser.parse_args()
    index_sources(args.pdf_directory, args.private_output)


if __name__ == "__main__":
    main()
