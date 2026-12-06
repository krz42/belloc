"""Пачкі кнігі (bookbatch): plan, status, export, apply, lint — на маленькай кнізе з test_bookcmd.

    python -X utf8 -m unittest discover -s tests
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "core"))
sys.path.insert(0, os.path.dirname(__file__))

from belloc import bookbatch, bookcmd, cli, documents  # noqa: E402
import test_bookcmd as base  # noqa: E402  (модулем: клас BookCmdTest тут не павінен запускацца другі раз)
from test_bookcmd import quiet, read  # noqa: E402


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


class BookBatchTest(unittest.TestCase):
    setUp = base.BookCmdTest.setUp
    tearDown = base.BookCmdTest.tearDown
    translate = base.BookCmdTest.translate

    def extract(self):
        quiet(bookcmd.extract, self.book)

    def spec(self, data):
        write(os.path.join(self.dir, "batches.json"), json.dumps(data, ensure_ascii=False))

    def test_plan_all_wave_two_and_covers_every_block(self):
        self.extract()
        code, out = quiet(bookbatch.plan, self.book, 2)
        self.assertEqual(code, 0)
        data = json.loads(read(os.path.join(self.dir, "batches.json")))
        sp = {k: v for k, v in data.items() if not k.startswith("_")}
        self.assertEqual({b["wave"] for b in sp.values()}, {2})            # пробную выбірае каардынатар
        self.assertIn("ch1-a", sp)
        batches = bookbatch.assign(self.book)
        got = {uid: [] for uid in ("ch1", "ch2")}
        for uid, ids in batches.values():
            got[uid] += ids
        self.assertEqual(got, {"ch1": ["p1", "p2", "p3"], "ch2": ["p1", "p2"]})
        with self.assertRaises(SystemExit):
            quiet(bookbatch.plan, self.book)                                 # ужо ёсць
        _, out = quiet(bookbatch.status, self.book)
        self.assertIn("пробнай пачкі няма", out)

    def test_assign_first_batch_claims_and_errors(self):
        self.extract()
        self.spec({"_c": "каментар", "a": {"unit": "ch1", "to": "p2", "wave": 1}, "rest": {"unit": "ch1"},
                   "b": {"unit": "ch2"}})
        self.assertEqual(bookbatch.assign(self.book),
                         {"a": ("ch1", ["p1", "p2"]), "rest": ("ch1", ["p3"]), "b": ("ch2", ["p1", "p2"])})
        for bad, msg in (({"x": {"unit": "ch9"}}, "«unit»"), ({"x": {"unit": "ch1", "from": "p9"}}, "«from»"),
                         ({"x": {"unit": "ch1", "from": "p3", "to": "p1"}}, "пасля «to»"),
                         ({"x": {"unit": "ch1", "wave": 0}}, "«wave»"), ({"x": {"unit": "ch1", "wave": True}}, "«wave»")):
            with self.subTest(bad=bad):
                self.spec(bad)
                with self.assertRaises(SystemExit) as cm:
                    bookbatch.assign(self.book)
                self.assertIn(msg, str(cm.exception))

    def test_export_apply_round_trip_keeps_bytes(self):
        self.extract()
        self.translate()
        # прабелы, якія dump нармалізаваў бы: пусты радок паміж тэкстам і зноскай, лішні ў канцы
        path = self.book.translation("ch1")
        write(path, read(path).replace("Першы абзац.[^1]\n\n[^1]", "Першы абзац.[^1]\n\n\n[^1]"))
        before = {u: read(self.book.translation(u)) for u in ("ch1", "ch2")}
        self.spec({"a": {"unit": "ch1", "to": "p2"}, "b": {"unit": "ch1"}, "c": {"unit": "ch2"}})
        quiet(bookbatch.export, self.book, ["a", "b", "c"])
        self.assertIn("Першы абзац.", read(bookbatch.work_path(self.book, "a")))
        self.assertIn("First paragraph.", read(bookbatch.work_path(self.book, "a", src=True)))
        code, out = quiet(bookbatch.apply, self.book, ["a", "b", "c"])
        self.assertEqual(code, 0)
        self.assertIn("a: перанесена 0, прапушчана 0", out)
        self.assertEqual({u: read(self.book.translation(u)) for u in ("ch1", "ch2")}, before)

    def test_apply_changes_only_translated_blocks(self):
        self.extract()                                       # пераклад пусты: нарыхтоўкі з хэшамі
        self.spec({"a": {"unit": "ch1", "to": "p2", "wave": 1}, "b": {"unit": "ch1", "wave": 2}})
        quiet(bookbatch.export, self.book, ["a", "b"])
        work = bookbatch.work_path(self.book, "a")
        blocks = documents.load(work)
        self.assertEqual([b.id for b in blocks], ["p1", "p2"])
        text = read(work).replace(f"<!-- p1 #{blocks[0].orig_hash} -->",
                                  f"<!-- p1 #{blocks[0].orig_hash} -->\n\n# Раздзел першы")
        # чужы блок (з пачкі b) і зменены арыгінал (іншы хэш) не пераносяцца
        text += "\n<!-- p3 #00000000 -->\n\nНе мой блок.\n"
        text = text.replace(f"<!-- p2 #{blocks[1].orig_hash} -->", "<!-- p2 #00000000 -->\n\nСтары.")
        write(work, text)
        code, out = quiet(bookbatch.apply, self.book, ["a"], dry_run=True)
        self.assertIn("(--dry-run", out)
        self.assertNotIn("Раздзел першы", read(self.book.translation("ch1")))
        code, out = quiet(bookbatch.apply, self.book, ["a"])
        self.assertEqual(code, 0, out)
        self.assertIn("p3 — не з гэтай пачкі", out)
        self.assertIn("p2 — арыгінал змяніўся", out)
        self.assertIn("a: перанесена 1, прапушчана 2", out)
        tr = documents.load(self.book.translation("ch1"))
        self.assertEqual([b.body for b in tr], ["# Раздзел першы", "", ""])
        _, out = quiet(bookbatch.status, self.book)
        self.assertRegex(out, r"a\s+1\s+ch1\s+2\s+\d+\s+1/2\s+2/2")   # у translation 1 з 2, у work 2 з 2
        self.assertNotIn("пробнай пачкі няма", out)

    def test_apply_refuses_broken_result(self):
        self.extract()
        self.spec({"a": {"unit": "ch1", "to": "p2"}, "b": {"unit": "ch1"}})
        quiet(bookbatch.export, self.book, ["a", "b"])
        for name, bid in (("a", "p2"), ("b", "p3")):
            work = bookbatch.work_path(self.book, name)
            h = next(b.orig_hash for b in documents.load(work) if b.id == bid)
            write(work, read(work).replace(f"<!-- {bid} #{h} -->",
                                           f"<!-- {bid} #{h} -->\n\nТэкст.[^t1]\n\n[^t1]: Зноска перакладчыка. Х."))
        before = read(self.book.translation("ch1"))
        code, out = quiet(bookbatch.apply, self.book, ["a", "b"])
        self.assertEqual(code, 1)
        self.assertIn("нічога не запісана", out)
        self.assertEqual(read(self.book.translation("ch1")), before)

    def test_export_adds_missing_hash_and_does_not_overwrite(self):
        self.extract()
        self.translate()
        path = self.book.translation("ch2")
        h = documents.load(path)[1].orig_hash
        write(path, read(path).replace(f"<!-- p2 #{h} -->", "<!-- p2 -->"))
        self.spec({"c": {"unit": "ch2"}})
        quiet(bookbatch.export, self.book, ["c"])
        self.assertEqual(documents.load(bookbatch.work_path(self.book, "c"))[1].orig_hash, h)
        write(bookbatch.work_path(self.book, "c"), "мой пераклад")
        _, out = quiet(bookbatch.export, self.book, ["c"])
        self.assertIn("не перазапісваю", out)
        self.assertEqual(read(bookbatch.work_path(self.book, "c")), "мой пераклад")

    def test_lint_checks_the_batch_pair(self):
        self.extract()
        self.spec({"a": {"unit": "ch1"}})
        quiet(bookbatch.export, self.book, ["a"])
        code, out = quiet(bookbatch.lint, self.book, ["a"], [])
        self.assertEqual(code, 1)
        self.assertIn("a/p1: пусты пераклад [памылка]", out)
        self.assertTrue(os.path.isfile(os.path.join(self.book.build, "lint-a.md")))

    def test_cli(self):
        self.extract()
        self.spec({"a": {"unit": "ch1", "wave": 1}, "b": {"unit": "ch2", "wave": 2}})
        code, out = quiet(cli.main, ["book", "batch", "export", self.dir, "--wave", "2"])
        self.assertEqual(code, 0)
        self.assertTrue(os.path.isfile(bookbatch.work_path(self.book, "b")))
        self.assertFalse(os.path.exists(bookbatch.work_path(self.book, "a")))
        for argv, msg in ((["book", "batch", "go", self.dir], "дзеянне"),
                          (["book", "batch", "export", self.dir], "пазначце пачкі"),
                          (["book", "batch", "export", self.dir, "zz"], "пачак няма"),
                          (["book", "check", self.dir, "лішняе"], "лішнія аргументы")):
            with self.subTest(argv=argv), self.assertRaises(SystemExit) as cm:
                quiet(cli.main, argv)
            self.assertIn(msg, str(cm.exception))


if __name__ == "__main__":
    unittest.main()
