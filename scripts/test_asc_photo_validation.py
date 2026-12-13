"""Regression for white-backed, transparent and unusable ASC product images."""

from io import BytesIO
import unittest

from PIL import Image, ImageDraw

from asc_photo_validation import load_product_photo


def encode(image, format):
    output = BytesIO()
    image.save(output, format, lossless=True)
    return output.getvalue()


class ProductPhotoTests(unittest.TestCase):
    def test_preserves_white_background_and_original_alpha(self):
        for format in ("PNG", "WEBP"):
            for background in ("white", (255, 255, 255, 255), (255, 255, 255, 120), (0, 0, 0, 0)):
                with self.subTest(format=format, background=background):
                    mode = "RGB" if background == "white" else "RGBA"
                    expected = Image.new(mode, (800, 800), background)
                    ImageDraw.Draw(expected).rectangle((100, 100, 700, 400), fill="red")
                    with load_product_photo(encode(expected, format), format, "GW-QA-001") as decoded:
                        actual_rgba = decoded.convert("RGBA")
                        expected_rgba = expected.convert("RGBA")
                        for point in ((200, 200), (0, 0)):
                            self.assertEqual(actual_rgba.getpixel(point), expected_rgba.getpixel(point))

    def test_rejects_blank_and_invisible_images(self):
        blanks = (
            Image.new("RGB", (800, 800), "white"),
            Image.new("RGBA", (800, 800), (110, 120, 130, 255)),
            Image.new("RGBA", (800, 800), (200, 20, 80, 0)),
        )
        ImageDraw.Draw(blanks[-1]).rectangle((100, 100, 500, 300), fill=(5, 10, 120, 0))
        for image in blanks:
            with self.subTest(mode=image.mode, background=image.getpixel((0, 0))):
                with self.assertRaisesRegex(ValueError, "no visible detail"):
                    load_product_photo(encode(image, "PNG"), "PNG", "GW-QA-001")

    def test_rejects_invalid_size_format_and_data(self):
        image = Image.new("RGB", (800, 800), "white")
        ImageDraw.Draw(image).rectangle((100, 100, 500, 300), fill="red")
        png = encode(image, "PNG")
        rejected = (
            (png[:len(png) // 2], "PNG", "cannot be decoded"),
            (b"not an image", "PNG", "cannot be decoded"),
            (png, "WEBP", "expected 800x800 WEBP"),
            (encode(image.resize((799, 800)), "PNG"), "PNG", "expected 800x800 PNG"),
        )
        for raw, expected_format, error in rejected:
            with self.subTest(format=expected_format, error=error):
                with self.assertRaisesRegex(ValueError, error):
                    load_product_photo(raw, expected_format, "GW-QA-001")

    def test_rejects_animated_png(self):
        first = Image.new("RGB", (800, 800), "white")
        second = Image.new("RGB", (800, 800), "red")
        animated = BytesIO()
        first.save(animated, "PNG", save_all=True, append_images=[second], duration=[100, 100])
        with self.assertRaisesRegex(ValueError, "single product photo"):
            load_product_photo(animated.getvalue(), "PNG", "GW-QA-001")


if __name__ == "__main__":
    unittest.main()
