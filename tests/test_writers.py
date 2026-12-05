"""Пісьменнікі кніг: Markdown, EPUB 3, PDF (Typst).

    python -X utf8 -m unittest discover -s tests
"""
import datetime as dt
import io
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from xml.dom import minidom

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "core"))

from belloc import documents  # noqa: E402
from belloc.documents import writers  # noqa: E402
from belloc.documents.writers import epub, markdown  # noqa: E402

META = {
    "title": "Маё мястэчка",
    "subtitle": "Успаміны",
    "original_title": "עיירתי",
    "english_title": "My Town",
    "original_language": "he",
    "author": {"name": "חיים", "be": "Хаім Чамярынскі", "file_as": "Tshemerinsky, Hayim"},
    "contributors": [{"name": "Рэдактар Р.", "role": "editor"}, {"name": "Мадэль", "role": "translator"}],
    "source": {"edition": "Выданне 1927 года", "url": "https://example.org/book?a=1&b=2"},
    "original": "book.pdf",
    "units": [{"id": "ch01", "pages": [1, 2]}, {"id": "ch02", "pages": [3, 4]}],
}
CH01 = """<!-- p1 -->
# Глава першая

<!-- p2 -->
Над *мястэчкам* апусцілася **ноч**.[^a] Знакі: #1 [x] $5 \\<tag> a_b_c 2 * 3 * 4 // -- ...

[^a]: Старое мястэчка.

    Другі абзац зноскі.

<!-- p3 -->
> Цытата адна.
>
> Цытата дзве.[^b]

[^b]: Зноска перакладчыка. Пра цытату.

<!-- p4 -->
- пункт адзін

<!-- p5 -->
- пункт два з [спасылкай](https://example.org/x?a=1&b=2)

<!-- p6 -->
![Мястэчка зімой: дахі пад снегам](images/town.png) Подпіс да выявы.

<!-- p7 -->
| Год | Падзея |
| --- | --- |
| 1927 | Выданне\\|кнігі |

<!-- p8 -->
Радок першы{BR}
радок другі\\
радок трэці.
""".replace("{BR}", "  ")
CH02 = """<!-- p1 -->
# Глава другая

<!-- p2 -->
## Раздзел

<!-- p3 -->
Тэкст.[^a]

[^a]: Іншая зноска з той жа меткай у іншай частцы.
"""


def tiny_png() -> bytes:
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    raw = zlib.compress(b"\x00\xff\x00\x00")
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", raw) + chunk(b"IEND", b""))


DATE = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.timezone.utc)


class WritersBase(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "images"))
        with open(os.path.join(self.root, "images", "town.png"), "wb") as f:
            f.write(tiny_png())
        self.ms = writers.Manuscript(META, [("ch01", documents.parse(CH01)), ("ch02", documents.parse(CH02))],
                                     self.root)

    def tearDown(self):
        shutil.rmtree(self.root)


class InlineTest(unittest.TestCase):
    def test_nodes(self):
        self.assertEqual(writers.inline("a *b* **c** [d](https://x.org) e[^1]"),
                         [("text", "a "), ("em", [("text", "b")]), ("text", " "), ("strong", [("text", "c")]),
                          ("text", " "), ("link", "https://x.org", [("text", "d")]), ("text", " e"), ("note", "1")])

    def test_not_emphasis(self):
        for s in ("2 * 3 * 4", "a_b_c", "* not *", "\\*x\\*"):
            with self.subTest(s=s):
                self.assertEqual([n[0] for n in writers.inline(s)], ["text"])

    def test_breaks(self):
        self.assertEqual(writers.inline("a  \nb\\\nc\nd<br>e"),
                         [("text", "a"), ("br",), ("text", "b"), ("br",), ("text", "c d"), ("br",), ("text", "e")])

    def test_tags_dropped(self):
        self.assertEqual(writers.plain(writers.inline("a <span>b</span> c")), "a b c")


class StructureTest(WritersBase):
    def test_kinds(self):
        kinds = [st[0] for _, st in writers.grouped(self.ms.parts[0][1])]
        self.assertEqual(kinds, ["heading", "paragraph", "quote", "list", "image", "table", "paragraph"])

    def test_table(self):
        st = writers.structure(self.ms.parts[0][1][6])
        self.assertTrue(st[2])
        self.assertEqual(writers.plain(st[1][1][1]), "Выданне|кнігі")

    def test_continuous_notes(self):
        self.assertEqual(self.ms.note_numbers(), {("ch01", "a"): 1, ("ch01", "b"): 2, ("ch02", "a"): 3})
        self.assertEqual([n[0] for n in self.ms.notes()], [1, 2, 3])

    def test_broken_notes_refused(self):
        ms = writers.Manuscript(META, [("ch01", documents.parse("<!-- p1 -->\nТэкст.[^x]\n"))], self.root)
        with self.assertRaises(writers.WriterError):
            ms.check()

    def test_image_outside_refused(self):
        ms = writers.Manuscript(META, [("ch01", documents.parse(
            "<!-- p1 -->\n![Апісанне выявы тут](../secret.png)\n"))], self.root)
        with self.assertRaises(writers.WriterError):
            ms.check()

    def test_colophon(self):
        rows = dict(writers.colophon(self.ms))
        self.assertIn("нейрапераклад", rows["Пераклад"])
        self.assertIn("Мадэль", rows["Пераклад"])
        self.assertEqual(rows["Рэдактар"], "Рэдактар Р.")


class MarkdownTest(WritersBase):
    def test_render(self):
        text = markdown.render(self.ms)
        self.assertTrue(text.startswith("# Маё мястэчка\n"))
        self.assertIn("\n## Глава першая\n", text)
        self.assertIn("\n### Раздзел\n", text)
        self.assertIn("**ноч**.[^1]", text)
        self.assertIn("[^1]: Старое мястэчка.\n\n    Другі абзац зноскі.", text)
        self.assertIn("Тэкст.[^3]\n\n[^3]: Іншая", text)
        self.assertIn("![Мястэчка зімой: дахі пад снегам](images/town.png) Подпіс да выявы.", text)
        self.assertIn("## Пра выданне", text)
        self.assertIn("нейрапераклад", text)

    def test_write_copies_images(self):
        out = os.path.join(self.root, "build", "book.md")
        markdown.write(self.ms, out)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "build", "images", "town.png")))


class EpubTest(WritersBase):
    def build(self, **opts):
        path = os.path.join(self.root, "book.epub")
        epub.write(self.ms, path, modified=DATE, **opts)
        return path

    def test_container(self):
        with zipfile.ZipFile(self.build()) as z:
            first = z.infolist()[0]
            self.assertEqual(first.filename, "mimetype")
            self.assertEqual(first.compress_type, zipfile.ZIP_STORED)
            self.assertEqual(z.read("mimetype"), b"application/epub+zip")
            for name in z.namelist():
                if name.endswith((".xhtml", ".opf", ".xml")):
                    minidom.parseString(z.read(name))      # well-formed XML

    def test_reproducible(self):
        with open(self.build(), "rb") as f:
            one = f.read()
        with open(self.build(), "rb") as f:
            self.assertEqual(one, f.read())

    def test_notes_and_backlinks(self):
        with zipfile.ZipFile(self.build()) as z:
            ch01 = z.read("OEBPS/ch01.xhtml").decode()
            ch02 = z.read("OEBPS/ch02.xhtml").decode()
            notes = z.read("OEBPS/notes.xhtml").decode()
        self.assertIn('epub:type="noteref" role="doc-noteref" id="r1" href="notes.xhtml#n1">[1]</a>', ch01)
        self.assertIn('id="r3" href="notes.xhtml#n3">[3]</a>', ch02)
        self.assertIn('<li id="n2" epub:type="endnote">', notes)
        self.assertIn('href="ch02.xhtml#r3" role="doc-backlink"', notes)
        self.assertIn("<p>Другі абзац зноскі.", notes)
        self.assertIn("#1 [x] $5 &lt;tag&gt; a_b_c 2 * 3 * 4 // -- ...", ch01)
        self.assertIn("Радок першы<br/>радок другі<br/>радок трэці.", ch01)
        self.assertIn('href="https://example.org/x?a=1&amp;b=2"', ch01)

    def test_metadata(self):
        with zipfile.ZipFile(self.build()) as z:
            opf = z.read("OEBPS/content.opf").decode()
        for part in ('<dc:title id="title">Маё мястэчка</dc:title>',
                     '<meta refines="#title" property="alternate-script" xml:lang="he">עיירתי</meta>',
                     '<meta refines="#title" property="alternate-script" xml:lang="en">My Town</meta>',
                     '<dc:creator id="author" xml:lang="he">חיים</dc:creator>',
                     '<meta refines="#author" property="alternate-script" xml:lang="be">Хаім Чамярынскі</meta>',
                     '<meta refines="#author" property="file-as">Tshemerinsky, Hayim</meta>',
                     'scheme="marc:relators">trl</meta>', "<dc:language>be</dc:language>",
                     '<meta property="dcterms:modified">2026-12-05T12:00:00Z</meta>',
                     'href="images/town.png" media-type="image/png"'):
            self.assertIn(part, opf)

    def test_cover(self):
        with zipfile.ZipFile(self.build(cover=tiny_png())) as z:
            opf = z.read("OEBPS/content.opf").decode()
            self.assertIn('properties="cover-image"', opf)
            self.assertIn('<itemref idref="cover"/>', opf.split("<spine>")[1].split("\n")[1])


@unittest.skipUnless(__import__("importlib").util.find_spec("typst"), "typst не ўсталяваны")
class PdfTest(WritersBase):
    def test_build(self):
        from pypdf import PdfReader
        from belloc.documents.writers import pdf
        data, warnings = pdf.render(self.ms, cover=tiny_png(), date=DATE)
        reader = PdfReader(io.BytesIO(data))
        text = " ".join(" ".join(p.extract_text().split()) for p in reader.pages)
        self.assertIn("Глава першая", text)
        self.assertIn("#1 [x] $5 <tag> a_b_c 2 * 3 * 4 // -- ...", text)
        self.assertIn("Другі абзац зноскі", text)
        self.assertIn("нейрапераклад", text)
        self.assertNotIn("Маё мястэчка", reader.pages[0].extract_text())     # старонка 1 — вокладка
        xmp = reader.xmp_metadata
        self.assertEqual(xmp.dc_title.get("he"), "עיירתי")
        self.assertEqual(xmp.dc_title.get("en"), "My Town")
        self.assertEqual(xmp.dc_creator, ["חיים"])
        self.assertIn("Мадэль", xmp.dc_contributor)
        self.assertEqual(reader.metadata.title, "Маё мястэчка")


if __name__ == "__main__":
    unittest.main()
