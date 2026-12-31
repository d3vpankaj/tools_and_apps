import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import photo_fit


def noisy(width, height):
    return Image.effect_noise((width, height), 60).convert("RGB")


class PhotoFitTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.out = self.dir / "out"

    def run_tool(self, *args):
        text = io.StringIO()
        with redirect_stdout(text), redirect_stderr(text):
            try:
                code = photo_fit.main([str(a) for a in args] + ["--out", str(self.out)])
            except SystemExit as stop:
                code = stop.code
        return code, text.getvalue()

    def test_fits_under_limit_and_keeps_shape_and_original(self):
        path = self.dir / "big.png"
        noisy(1200, 800).save(path)
        original = path.read_bytes()
        code, _ = self.run_tool(path, "--max", "100KB")
        result = self.out / "big.jpg"
        self.assertEqual(code, 0)
        self.assertLessEqual(result.stat().st_size, 100_000)
        with Image.open(result) as image:
            self.assertAlmostEqual(image.width / image.height, 1.5, delta=0.02)
        self.assertEqual(path.read_bytes(), original)

    def test_exact_pixel_size(self):
        path = self.dir / "a.jpg"
        noisy(900, 700).save(path)
        code, _ = self.run_tool(path, "--max", "150KB", "--size", "413x531")
        self.assertEqual(code, 0)
        with Image.open(self.out / "a.jpg") as image:
            self.assertEqual(image.size, (413, 531))

    def test_small_photo_keeps_its_pixels(self):
        path = self.dir / "small.png"
        Image.new("RGB", (300, 200), "teal").save(path)
        self.run_tool(path, "--max", "1MB")
        with Image.open(self.out / "small.jpg") as image:
            self.assertEqual(image.size, (300, 200))

    def test_turns_sideways_photo_and_drops_metadata(self):
        path = self.dir / "phone.jpg"
        exif = Image.Exif()
        exif[0x0112] = 6
        exif[0x010F] = "SomeCamera"
        exif.get_ifd(0x8825)[1] = "N"
        noisy(400, 200).save(path, exif=exif, comment=b"private")
        self.run_tool(path, "--max", "500KB")
        with Image.open(self.out / "phone.jpg") as image:
            self.assertEqual(image.size, (200, 400))
            self.assertEqual(len(image.getexif()), 0)
            self.assertNotIn("comment", image.info)

    def test_see_through_becomes_white(self):
        for mode in ("RGBA", "LA", "P"):
            with self.subTest(mode=mode):
                path = self.dir / f"{mode}.png"
                Image.new("RGBA", (50, 50), (0, 0, 0, 0)).convert(mode).save(
                    path, **({"transparency": 0} if mode == "P" else {}))
                self.run_tool(path, "--max", "50KB")
                with Image.open(self.out / f"{mode}.jpg") as image:
                    self.assertGreater(min(image.getpixel((25, 25))), 250)

    def test_other_colour_modes(self):
        for mode, suffix in (("CMYK", "jpg"), ("L", "png"), ("1", "png"), ("I;16", "png")):
            with self.subTest(mode=mode):
                path = self.dir / f"m{ord(mode[0])}{len(mode)}.{suffix}"
                Image.new(mode, (60, 60)).save(path)
                code, text = self.run_tool(path, "--max", "50KB")
                self.assertEqual(code, 0, text)

    def test_16_bit_scan_keeps_its_greys(self):
        path = self.dir / "scan.png"
        Image.new("I;16", (60, 60), 32768).save(path)
        self.run_tool(path, "--max", "50KB")
        with Image.open(self.out / "scan.jpg") as image:
            self.assertAlmostEqual(image.getpixel((30, 30))[0], 128, delta=3)

    def test_never_overwrites(self):
        path = self.dir / "a.png"
        noisy(100, 100).save(path)
        noisy(100, 100).save(self.dir / "a.jpg")
        self.run_tool(path, self.dir / "a.jpg", "--max", "50KB")
        self.run_tool(path, "--max", "50KB")
        self.assertEqual(sorted(p.name for p in self.out.iterdir()),
                         ["a-2.jpg", "a-3.jpg", "a.jpg"])

    def test_bad_files_do_not_stop_good_ones(self):
        (self.dir / "fake.jpg").write_text("hello")
        (self.dir / "empty.png").write_bytes(b"")
        (self.dir / "notes.txt").write_text("skip me")
        good = self.dir / "good.jpg"
        noisy(300, 300).save(good)
        (self.dir / "cut.jpg").write_bytes(good.read_bytes()[:2000])
        code, text = self.run_tool(self.dir, self.dir / "gone.jpg", "--max", "50KB")
        self.assertEqual(code, 1)
        self.assertEqual(text.count("FAILED"), 4)
        self.assertIn("1 of 5 saved", text)
        self.assertNotIn("notes.txt", text)

    def test_impossible_limits(self):
        path = self.dir / "a.png"
        noisy(500, 500).save(path)
        for extra in (["--max", "0.1KB"], ["--max", "2KB", "--size", "2000x2000"]):
            code, text = self.run_tool(path, *extra)
            self.assertEqual(code, 1)
            self.assertIn("FAILED", text)

    def test_warns_below_minimum(self):
        path = self.dir / "plain.png"
        Image.new("RGB", (100, 100), "white").save(path)
        code, text = self.run_tool(path, "--max", "50KB", "--min", "20KB")
        self.assertEqual(code, 1)
        self.assertIn("below your --min", text)

    def test_very_long_thin_photo(self):
        path = self.dir / "thin.png"
        noisy(5000, 3).save(path)
        code, text = self.run_tool(path, "--max", "5KB")
        self.assertEqual(code, 0, text)

    def test_bad_options(self):
        path = self.dir / "a.png"
        noisy(20, 20).save(path)
        for extra in (["--max", "big"], ["--max", "-5KB"], ["--max", "0KB"], [],
                      ["--max", "9KB", "--size", "0x10"], ["--max", "9KB", "--size", "wide"],
                      ["--max", "9KB", "--min", "20KB"]):
            with self.subTest(extra=extra):
                code, text = self.run_tool(path, *extra)
                self.assertEqual(code, 2)
                self.assertNotIn("Traceback", text)


if __name__ == "__main__":
    unittest.main()
