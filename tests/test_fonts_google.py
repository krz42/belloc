"""Шрыфты з Google Fonts: спампоўка па патрэбе (без сеткі — падменены get), ланцужок пакрыцця.

    python -X utf8 -m unittest discover -s tests
"""
import os
import shutil
import sys
import tempfile
import unittest
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "core"))

from belloc import book  # noqa: E402
from belloc.fonts import google  # noqa: E402
from test_book import VALID  # noqa: E402

CSS = """@font-face {
  font-family: 'Test Serif';
  font-style: italic;
  font-weight: 400;
  src: url(https://fonts.gstatic.com/s/testserif/v1/a.ttf) format('truetype');
}
@font-face {
  font-family: 'Test Serif';
  font-style: normal;
  font-weight: 700;
  src: url(https://fonts.gstatic.com/s/testserif/v1/b.ttf) format('truetype');
}
@font-face {
  font-family: 'Test Serif';
  font-style: normal;
  font-weight: 400;
  src: url(https://evil.example/c.ttf) format('truetype');
}
"""


class FakeGet:
    def __init__(self, refuse_axes=False):
        self.calls = []
        self.refuse_axes = refuse_axes

    def __call__(self, url):
        self.calls.append(url)
        if url.startswith(google.CSS_API):
            if self.refuse_axes and ":" in url.split("family=")[1]:
                raise urllib.error.HTTPError(url, 400, "Bad Request", {}, None)
            return CSS.encode()
        return b"FONT:" + url.encode()


class FetchTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.root)

    def test_fetch_and_cache(self):
        get = FakeGet()
        files = google.fetch("Test Serif", self.root, get)
        self.assertEqual([os.path.basename(f) for f in files], ["test-serif-400i.ttf", "test-serif-700.ttf"])
        with open(files[0], "rb") as f:
            self.assertEqual(f.read(), b"FONT:https://fonts.gstatic.com/s/testserif/v1/a.ttf")
        self.assertFalse(any("evil.example" in c for c in get.calls))     # толькі fonts.gstatic.com
        again = FakeGet()
        self.assertEqual(google.fetch("Test Serif", self.root, again), files)
        self.assertEqual(again.calls, [])

    def test_fewer_axes_on_400(self):
        get = FakeGet(refuse_axes=True)
        self.assertEqual(len(google.fetch("Test Serif", self.root, get)), 2)
        self.assertTrue(get.calls[2].endswith("family=Test+Serif"))

    def test_builtin_and_bad_names(self):
        self.assertEqual(google.fetch("Libertinus Serif", self.root, FakeGet()), [])
        for name in ("../x", "Inter&display=swap", ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                google.fetch(name, self.root, FakeGet())

    def test_ensure(self):
        got = google.ensure({"title": "Test Serif", "text": ["Libertinus Serif"], "extra": ["Test Serif"]},
                            self.root, FakeGet())
        self.assertEqual(list(got), ["Test Serif", "Libertinus Serif"])


class SpecTest(unittest.TestCase):
    def test_problems(self):
        self.assertEqual(google.problems({"title": "Inter", "text": ["Noto Serif", "Libertinus Serif"]}), [])
        for spec in ("Inter", {"body": "Inter"}, {"text": []}, {"text": "Inter&x"}, {"extra": [5]}):
            with self.subTest(spec=spec):
                self.assertTrue(google.problems(spec))
        self.assertTrue(book.validate({**VALID, "fonts": {"text": 5}}))

    def test_families(self):
        self.assertEqual(google.families({"text": "A"}, "text"), ["A"])
        self.assertEqual(google.families({"extra": ["A", "B"]}, "extra"), ["A", "B"])
        self.assertEqual(google.families(None, "title"), [])


@unittest.skipUnless(__import__("importlib").util.find_spec("fontTools"), "fonttools не ўсталяваны")
class ChainTest(unittest.TestCase):
    def setUp(self):
        from fontTools.fontBuilder import FontBuilder
        self.root = tempfile.mkdtemp()

        def make(name, chars):
            fb = FontBuilder(1000, isTTF=True)
            glyphs = [".notdef"] + [f"g{ord(c)}" for c in chars]
            fb.setupGlyphOrder(glyphs)
            fb.setupCharacterMap({ord(c): f"g{ord(c)}" for c in chars})
            from fontTools.pens.ttGlyphPen import TTGlyphPen
            pen = TTGlyphPen(None)
            empty = pen.glyph()
            fb.setupGlyf({g: empty for g in glyphs})
            fb.setupHorizontalMetrics({g: (500, 0) for g in glyphs})
            fb.setupHorizontalHeader()
            fb.setupNameTable({"familyName": name, "styleName": "Regular"})
            fb.setupOS2()
            fb.setupPost()
            path = os.path.join(self.root, name + ".ttf")
            fb.save(path)
            return path
        self.cyr = make("Cyr", "абвў")
        self.heb = make("Heb", "אב")

    def tearDown(self):
        shutil.rmtree(self.root)

    def test_chain(self):
        self.assertEqual(google.chain_missing([[self.cyr], [self.heb]], "абўאב"), "")
        self.assertEqual(google.chain_missing([[self.cyr]], "абўאב"), "אב")
        self.assertEqual(google.chain_missing([[self.cyr], [self.heb]], "абгא"), "г")


if __name__ == "__main__":
    unittest.main()
