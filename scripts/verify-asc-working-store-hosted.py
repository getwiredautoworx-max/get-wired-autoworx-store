"""Compare the authorised Cloudflare preview with its packaged release."""
import argparse
import hashlib
import json
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

HOST_SUFFIX = ".get-wired-autoworx-store.pages.dev"
ROUTES = {
    "qa-build-result.json", "index-new.html", "owner-preview.html", "preview-category.html",
    "assets/category-tree.json", "assets/new-parts-review.json", "assets/asc-collections.json",
    "assets/audio-catalogue-primary-preview.json",
}


def checked_url(base):
    url = urlsplit(base)
    if (url.scheme != "https" or not url.hostname or not url.hostname.endswith(HOST_SUFFIX)
            or url.netloc != url.hostname or url.path not in {"", "/"} or url.query or url.fragment):
        raise ValueError("Expected the authorised Cloudflare preview URL")
    return base.rstrip("/")


def verify(name, expected, base, commit):
    request = Request(f"{base}/{quote(name)}?verify={commit}",
                      headers={"Accept-Encoding": "identity", "Cache-Control": "no-cache"})
    for wait in (0, 1, 3, 8):
        if wait:
            time.sleep(wait)
        try:
            with urlopen(request, timeout=20) as response:
                if urlsplit(response.url).netloc == urlsplit(base).netloc:
                    if hashlib.sha256(response.read()).hexdigest() == expected:
                        return name, True
        except (OSError, URLError):
            continue
    return name, False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("preview", nargs="+", type=checked_url)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    if manifest["preview_only"] is not True:
        raise ValueError("Expected a preview-only manifest")
    files = manifest["files"]
    archive_path = args.manifest.with_name("Get-Wired-AutoWorx-Axxess-full-store.zip")
    if hashlib.sha256(archive_path.read_bytes()).hexdigest() != manifest["zip_sha256"]:
        raise ValueError("Package archive does not match the manifest")
    with zipfile.ZipFile(archive_path) as archive:
        parts = json.loads(archive.read("assets/new-parts-review.json"))["records"]
    expected_images = {row["imageUrl"] for row in parts}
    images = {name for name in files if name.startswith("assets/new-parts/") and name.endswith(".webp")}
    if len(parts) != manifest["asc"] or len(expected_images) != len(parts) or not expected_images <= images or not ROUTES <= files.keys():
        raise ValueError("Package is missing ASC assets or required storefront routes")
    for base in args.preview:
        # Verify the build marker before scheduling the full image comparison.
        marker, matches = verify("qa-build-result.json", files["qa-build-result.json"], base, manifest["commit"])
        if not matches:
            raise ValueError(f"Hosted build marker differs at {base}/{marker}")
        with ThreadPoolExecutor(max_workers=12) as pool:
            checks = pool.map(lambda name: verify(name, files[name], base, manifest["commit"]), sorted(images | ROUTES))
            failures = [name for name, match in checks if not match]
        if failures:
            raise ValueError(f"Hosted release differs at {base}: {len(failures)} files, first ten {failures[:10]}")
        print(f"ASC_HOSTED_RELEASE_PASS {base} routes={len(ROUTES)} images={len(images)}")


if __name__ == "__main__":
    main()
