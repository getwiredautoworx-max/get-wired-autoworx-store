"""Apply the shared search and header UI to a verified stocked preview package."""
import argparse
import io
import runpy
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def replace_section(html, template, start, end):
    def bounds(content):
        first = content.index(start)
        last = content.index(end, first + len(start))
        return first, last

    first, last = bounds(html)
    new_first, new_last = bounds(template)
    return html[:first] + template[new_first:new_last] + html[last:]


def update_ui(path, template):
    source = template.read_text()
    html = path.read_text()
    for start, end in (
        (".pictureSearchBtn{background:", ".partSearchHint{"),
        ('<div id="partSearchDialog"', "</div></div><script>"),
        (" const overlay=document.getElementById('partSearchDialog')", " input.addEventListener('input',runPartSearch)"),
    ):
        html = replace_section(html, source, start, end)
    path.write_text(html)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("commit")
    args = parser.parse_args()

    api = runpy.run_path(str(ROOT / "scripts/assemble-asc-working-store.py"))
    manifest = api["load"](args.baseline / "release-manifest.json")
    api["require"](manifest["commit"] == "3bdbcec289cf5ee90e1203227c9ca708919c7394" and
                   manifest["products"] == 3654 and manifest["preview_only"] is True,
                   "Unexpected verified catalogue baseline")
    args.output.mkdir()
    content = (args.baseline / api["ARCHIVE"]).read_bytes()
    api["require"](api["digest"](content) == manifest["zip_sha256"], "Unexpected candidate package hash")
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        files = manifest["files"]
        api["require"](len(archive.namelist()) == len(files) and set(archive.namelist()) == set(files),
                       "Unexpected candidate archive entries")
        for name, expected in files.items():
            path = args.output / api["safe_path"](name)
            raw = archive.read(name)
            api["require"](api["digest"](raw) == expected, f"Baseline asset differs: {name}")
            if name not in {".htaccess", "robots.txt"}:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
    page = args.output / "index-new.html"
    update_ui(page, ROOT / "index-new.html")
    css = "assets/storefront-subpage-shell.css"
    shutil.copyfile(ROOT / css, args.output / css)

    marker_path = args.output / "qa-build-result.json"
    marker = api["load"](marker_path)
    marker.update(commit=args.commit, storefront_ui_baseline=manifest["commit"])
    api["write"](marker_path, marker)
    changed = {"index-new.html", css, "qa-build-result.json", ".htaccess", "robots.txt"}
    for name, expected in manifest["files"].items():
        if name not in changed:
            api["require"](api["digest"]((args.output / name).read_bytes()) == expected,
                           f"Catalogue release asset changed: {name}")
    api["package"](args.output, args.package, args.commit)


if __name__ == "__main__":
    main()
