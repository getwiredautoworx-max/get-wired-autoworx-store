"""Extend the verified working-store archive without changing existing listings."""
import argparse
import hashlib
import json
import re
import shutil
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

BASELINE = "7622f5de65bdef7481ce479c614338c99b57b7b2"
BASELINE_ARTIFACT = "8443c2dfc95b8a4e062e14c831bfe0dc6df1d98ccc16097cd0fbae17a3bb49df"
ARCHIVE = "Get-Wired-AutoWorx-Axxess-full-store.zip"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_path(name):
    path = PurePosixPath(name)
    require(not path.is_absolute() and "\\" not in name and ".." not in path.parts, "Unsafe release path")
    return path


def load(path):
    return json.loads(path.read_text())


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False))


def restore(artifact, output):
    require(digest(artifact.read_bytes()) == BASELINE_ARTIFACT, "Unexpected GitHub artifact hash")
    with zipfile.ZipFile(artifact) as outer:
        manifest = json.loads(outer.read("release-manifest.json"))
        inner = outer.read(ARCHIVE)
    require(manifest["commit"] == BASELINE and manifest["products"] == 2758 and
            manifest["asc"] == 2139 and manifest["audio"] == 619 and manifest["preview_only"] and
            digest(inner) == manifest["zip_sha256"], "Unexpected baseline provenance")
    from io import BytesIO
    with zipfile.ZipFile(BytesIO(inner)) as archive:
        require(len(archive.namelist()) == len(manifest["files"]) and
                set(archive.namelist()) == set(manifest["files"]), "Baseline archive manifest mismatch")
        for name, expected in manifest["files"].items():
            path = safe_path(name)
            raw = archive.read(name)
            require(digest(raw) == expected, f"Baseline file hash mismatch: {name}")
            if name not in {".htaccess", "robots.txt"}:
                target = output / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
    return manifest


def find_or_create(categories, parent, name, image):
    key = lambda label: re.sub(r"[^a-z0-9]+", "-", label.casefold()).strip("-")
    matches = [node for node in categories if node["parent_id"] == parent and key(node["name"]) == key(name)]
    if name == "Seat Covers" and not matches:
        matches = [node for node in categories if node["id"] == "b4332bab-a908-4c27-9fe4-68965617620e"]
        require(len(matches) == 1 and matches[0]["parent_id"] == parent and
                matches[0]["name"] == "Seat Covers & Interior Accessories" and
                not matches[0]["direct_active_products"] and
                not any(node["parent_id"] == matches[0]["id"] for node in categories), "Seat Covers category conflicts")
        matches[0].update(name=name, slug=key(name))
    require(len(matches) <= 1, f"Ambiguous category: {name}")
    if matches:
        node = matches[0]
    else:
        slug = key(name)
        root_id = "owner-" + slug
        reserved = {
            ("owner-engine-spares", "Thermostats"): "owner-thermostats",
            ("owner-engine-spares", "Thermostat Housings"): "owner-thermostat-housings",
            ("f98e7589-20a0-4825-9707-2680d29e5cb6", "Steering Wheel Covers"): "owner-steering-wheel-covers",
        }
        node_id = root_id if parent is None else reserved.get((parent, name), f"{parent}-{slug}")
        require(not any(node["id"] == node_id for node in categories), f"Conflicting category ID: {node_id}")
        node = {"id": node_id, "name": name, "parent_id": parent, "slug": slug, "direct_active_products": 0,
                "sort_order": 50}
        categories.append(node)
    node.update(active=True, imageUrl=node.get("imageUrl") or image)
    return node


def integrate(output, intake, commit):
    path = output / "assets/new-parts-review.json"
    parts = load(path)
    taxonomy = output / "assets/category-tree.json"
    tree = load(taxonomy)
    categories = tree["categories"]
    incoming = load(intake / "asc-candidates.json")
    original = {row["publicSku"] for row in parts["records"]}
    require(len(original) == len(parts["records"]) == 2139, "Unexpected ASC baseline count")
    seen = set(original)
    added_roots = {}
    changed_categories = set()
    direct_categories = set()
    for candidate in incoming["records"]:
        row = dict(candidate)
        require(row["publicSku"] not in seen, "Duplicate public SKU in release")
        seen.add(row["publicSku"])
        source_route = row.pop("route")
        route = [name for index, name in enumerate(source_route) if index == 0 or name != source_route[index - 1]]
        image = safe_path(row["imageUrl"])
        require(image.parts == ("assets", "new-parts", f'{row["publicSku"]}.webp'), "Unexpected candidate image")
        target = output / image
        require(not target.exists(), "Candidate image collides with baseline")
        shutil.copyfile(intake / image, target)
        parent = None
        for depth, name in enumerate(route):
            node = find_or_create(categories, parent, name, image.as_posix())
            changed_categories.add(node["id"])
            if depth == 0:
                added_roots[node["id"]] = node["name"]
            if depth == len(route) - 1:
                node["direct_active_products"] += 1
                direct_categories.add(node["id"])
            parent = node["id"]
        row.update(category=route[0], subcategory=route[-1], categoryId=parent)
        parts["records"].append(row)

    # A category can have its own products and children. Links should let customers reach both.
    parents = {node["parent_id"] for node in categories}
    for node in categories:
        if node["id"] not in changed_categories:
            continue
        if node["id"] in parents and node.get("nativeParts"):
            node.pop("nativeParts")
        elif node["id"] not in parents and node["id"] in direct_categories:
            node["nativeParts"] = True
    require(sum(node["direct_active_products"] for node in categories) == len(seen) + 619,
            "Category counts do not match release products")
    write(path, parts)
    write(taxonomy, tree)
    for collection in incoming["collections"].values():
        require(len(set(collection)) == len(collection) and set(collection) <= seen - original,
                "Collection refers to duplicate or unknown products")
    write(output / "assets/asc-collections.json", incoming["collections"])
    update_navigation(output, added_roots, incoming["collections"])

    marker_path = output / "qa-build-result.json"
    marker = load(marker_path)
    require(marker["commit"] == BASELINE and marker["preview_only"], "Unexpected working-store marker")
    marker.update(commit=commit, baseline_commit=BASELINE)
    marker["new_parts"] = {"review_records": len(seen), "added": len(seen) - len(original),
                           "categories": dict(Counter(row["category"] for row in parts["records"])),
                           "total_native_products": len(seen) + 619,
                           "catalogue_sha256": digest(path.read_bytes())}
    write(marker_path, marker)


def update_navigation(output, roots, collections):
    page = output / "index-new.html"
    html = page.read_text()
    anchor = "'owner-workshop-tools','owner-marine','owner-trailer-towing','owner-body-exterior-spares'];"
    require(html.count(anchor) == 1, "Homepage root navigation changed upstream")
    extras = [key for key in roots if not key.startswith(("f98e7589", "6cc56033")) and repr(key) not in html]
    html = html.replace(anchor, anchor[:-2] + "".join("," + json.dumps(key) for key in extras) + "];", 1)
    selection = "const list=selected?products.filter(p=>ids(selected.id).includes(p.category_id)):products;"
    require(html.count(selection) == 1, "Native storefront selection changed upstream")
    html = html.replace(selection, """
 const collectionName=new URLSearchParams(location.search).get('collection');
 const collectionMap=COLLECTIONS;
 const collectionIds=Object.hasOwn(collectionMap,collectionName)?new Set(collectionMap[collectionName]):null;
 const list=collectionIds?products.filter(p=>collectionIds.has(p.public_sku)):selected?products.filter(p=>ids(selected.id).includes(p.category_id)):products;
 const section=document.getElementById('shop');
 const nav=document.createElement('nav');
 nav.setAttribute('aria-label','Catalogue collections');
 for(const name of Object.keys(collectionMap)){
   const a=document.createElement('a');a.href='?ownerPreview=1&collection='+encodeURIComponent(name)+'#shop';
   a.textContent=name;nav.append(a,document.createTextNode(' · '));
 }
 nav.append(document.createTextNode('Confirm exact vehicle fitment before ordering.'));
 section.prepend(nav);
 if(collectionIds){section.querySelector('.sectionTitle h2').textContent=collectionName;}
""".replace("COLLECTIONS", json.dumps(collections).replace("<", r"\u003c")), 1)
    page.write_text(html)
    page = output / "preview-category.html"
    html = page.read_text()
    anchor = "['Body & Exterior Spares','owner-body-exterior-spares']];"
    require(html.count(anchor) == 1, "Category root navigation changed upstream")
    html = html.replace(anchor, anchor[:-2] + "".join("," + json.dumps([roots[key], key]) for key in extras) + "];", 1)
    anchor = "if(children.length){render(children.map(c=>({...c,count:total(c)})),current.name,'Choose a subcategory to browse products.');return}"
    require(html.count(anchor) == 1, "Category child navigation changed upstream")
    html = html.replace(anchor, """if(children.length){
 render(children.map(c=>({...c,count:total(c)})),current.name,'Choose a subcategory to browse products.');
 if(current.direct_active_products>0){
   const a=document.createElement('a');a.href='index-new.html?ownerPreview=1&category='+encodeURIComponent(current.id)+'#shop';
   a.textContent='Browse all '+current.name+' products';document.getElementById('grid').before(a);
 }
 return}""", 1)
    page.write_text(html)


def package(output, release, commit):
    files = {}
    for path in sorted(output.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(output).as_posix()
        require(not path.is_symlink() and (rel == "_headers" or path.suffix.lower() in
                {".html", ".js", ".css", ".json", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico",
                 ".woff", ".woff2", ".txt"}), f"Unexpected release asset: {rel}")
        require(not any(part.startswith(".") or part.lower() in {"suppliers", "staging", "supabase", "releases"}
                        for part in safe_path(rel).parts), f"Private release asset: {rel}")
        files[rel] = path.read_bytes()
    files[".htaccess"] = (b'Options -Indexes\nDirectoryIndex index.html\n<IfModule mod_headers.c>\n'
                          b'Header always set X-Robots-Tag "noindex, nofollow"\n'
                          b'Header always set X-Content-Type-Options "nosniff"\n'
                          b'Header always set X-Frame-Options "SAMEORIGIN"\n</IfModule>\n')
    files["robots.txt"] = b"User-agent: *\nDisallow: /\n"
    release.mkdir()
    archive_path = release / ARCHIVE
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, raw in files.items():
            archive.writestr(name, raw)
    hashes = {name: digest(raw) for name, raw in files.items()}
    with zipfile.ZipFile(archive_path) as archive:
        require(archive.testzip() is None and all(digest(archive.read(name)) == value for name, value in hashes.items()),
                "Packaged store did not match the working build")
    counts = load(output / "qa-build-result.json")["new_parts"]
    write(release / "release-manifest.json",
          {"commit": commit, "preview_only": True, "asc": counts["review_records"], "audio": 619,
           "products": counts["total_native_products"], "zip_sha256": digest(archive_path.read_bytes()), "files": hashes})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("artifact", "intake", "output", "release"):
        parser.add_argument(name, type=Path)
    parser.add_argument("commit")
    args = parser.parse_args()
    require(not args.output.exists() and not args.release.exists(), "Use new output directories")
    manifest = restore(args.artifact, args.output)
    integrate(args.output, args.intake, args.commit)
    for name, before in manifest["files"].items():
        if name.startswith(("assets/audio-", "preview-audio")):
            require(digest((args.output / name).read_bytes()) == before, f"Audio asset altered: {name}")
    package(args.output, args.release, args.commit)


if __name__ == "__main__":
    main()
