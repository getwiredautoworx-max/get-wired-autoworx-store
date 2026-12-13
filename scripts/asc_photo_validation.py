"""Structural checks for ASC product photos. Visual and SKU approval remain separate."""

from io import BytesIO

from PIL import Image


def load_product_photo(raw, expected_format, sku):
    """Verify and decode an 800 × 800 PNG or WebP without changing its pixels."""
    try:
        with Image.open(BytesIO(raw)) as image:
            if image.format != expected_format or image.size != (800, 800):
                raise ValueError(f"{sku}: expected 800x800 {expected_format}")
            if getattr(image, "is_animated", False):
                raise ValueError(f"{sku}: expected a single product photo")
            image.verify()
        with Image.open(BytesIO(raw)) as image:
            image.load()
            decoded = image.copy()
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(f"{sku}: product photo cannot be decoded") from exc

    # Only assess visible pixels against the storefront's white background.
    # An RGB/opaque source and a source with partial alpha both remain intact.
    with decoded.convert("RGBA") as rgba, Image.new("RGBA", rgba.size, "white") as white:
        with Image.alpha_composite(white, rgba).convert("RGB") as visible:
            has_detail = any(low < high for low, high in visible.getextrema())
    if not has_detail:
        decoded.close()
        raise ValueError(f"{sku}: product photo has no visible detail")
    return decoded
