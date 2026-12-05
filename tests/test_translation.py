"""Пара «арыгінал — пераклад» дакумента: праверкі і пары для лінтэра.

    python -X utf8 -m unittest discover -s tests
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "core"))

from belloc import documents  # noqa: E402
from belloc.documents import translation  # noqa: E402

SOURCE = documents.parse("""<!-- p1: 1 -->
# Chapter one

<!-- p2: 1 -->
The river was wide.[^1]

[^1]: Near the mill.

<!-- p3: 2 -->
![](images/mill.png)
""")

GOOD = """<!-- p1 -->
# Глава першая

<!-- p2 -->
Рака была шырокая.[^1][^t1]

[^1]: Каля млына.
[^t1]: Зноска перакладчыка. Млын стаяў на поўначы.

<!-- p3 -->
![Драўляны млын на беразе ракі](images/mill.png)
"""


def found(text, **kw):
    return [str(f) for f in translation.check(SOURCE, documents.parse(text), **kw)]


class CheckTest(unittest.TestCase):
    def test_good_translation(self):
        self.assertEqual(found(GOOD), [])

    def test_missing_extra_and_order(self):
        text = GOOD.replace("<!-- p1 -->\n# Глава першая\n", "<!-- p9 -->\n# Глава першая\n")
        self.assertEqual(found(text), ["p1: няма перакладу блока", "p9: блока няма ў арыгінале"])
        swapped = "<!-- p2 -->\nА.\n\n<!-- p1 -->\n# Б\n\n<!-- p3 -->\n![Драўляны млын на беразе](a.png)\n"
        self.assertIn("блокі перакладу ідуць не ў парадку арыгінала", found(swapped))

    def test_empty_and_kind(self):
        self.assertIn("p1: пусты пераклад", found(GOOD.replace("# Глава першая", "")))
        self.assertIn("p1: від блока «heading 2», а ў арыгінале «heading 1»",
                      found(GOOD.replace("# Глава першая", "## Глава першая")))
        self.assertIn("p1: від блока «paragraph», а ў арыгінале «heading 1»",
                      found(GOOD.replace("# Глава першая", "Глава першая")))

    def test_notes(self):
        self.assertIn("p2: зноска арыгінала [^1] не перакладзена",
                      found(GOOD.replace("[^1][^t1]", "[^t1]").replace("[^1]: Каля млына.\n", "")))
        self.assertIn("p2: зноска [^t1] не з арыгінала — пачні яе з «Зноска перакладчыка»",
                      found(GOOD.replace("Зноска перакладчыка. ", "")))

    def test_note_marks_when_several_kinds(self):
        kinds = {"1": "editor"}
        source = documents.parse("<!-- p1 -->\nA.[^1] B.[^2]\n\n[^1]: x\n[^2]: y\n")
        text = "<!-- p1 -->\nА.[^1] Б.[^2]\n\n[^1]: Зноска рэдактара. Ікс.\n[^2]: Ігрэк.\n"
        marks = {"author": "Зноска аўтара"}
        found_ = [str(f) for f in translation.check(source, documents.parse(text), kinds, marks)]
        self.assertEqual(found_, ["p1: зноска [^2] мусіць пачынацца з «Зноска аўтара»"])

    def test_alt_text_is_checked(self):
        self.assertIn("p3: няма апісання выявы (alt)",
                      found(GOOD.replace("Драўляны млын на беразе ракі", "")))

    def test_stale_and_untranslated(self):
        blocks = documents.parse(GOOD)
        self.assertEqual(translation.stamp(SOURCE, blocks), 3)
        stamped = documents.dump(blocks, anchors=False)
        self.assertIn(f"<!-- p2 #{translation.short_hash(SOURCE[1])} -->", stamped)
        self.assertEqual(found(stamped), [])
        changed = stamped.replace(translation.short_hash(SOURCE[1]), "00000000")
        self.assertEqual(found(changed), ["p2: арыгінал змяніўся пасля перакладу — правер блок"])
        self.assertIn("p1: тэкст арыгінала без перакладу",
                      found(GOOD.replace("# Глава першая", "# Chapter one")))

    def test_skeleton(self):
        sk = translation.skeleton(SOURCE)
        text = documents.dump(sk, anchors=False)
        self.assertEqual(documents.parse(text)[0].src_hash, translation.short_hash(SOURCE[0]))
        self.assertEqual(found(text).count("p1: пусты пераклад"), 1)


class PairsTest(unittest.TestCase):
    def test_pairs_and_translator_notes(self):
        paired, mono = translation.pairs(SOURCE, documents.parse(GOOD), "ch01")
        self.assertEqual(paired, {"Chapter one": "Глава першая",
                                  "The river was wide.": "Рака была шырокая.",
                                  "Near the mill.": "Каля млына.",
                                  "images/mill.png": "Драўляны млын на беразе ракі"})
        self.assertEqual(mono, {"ch01/p2/^t1": "Зноска перакладчыка. Млын стаяў на поўначы."})


if __name__ == "__main__":
    unittest.main()
