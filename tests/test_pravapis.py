"""Правілы правапісу па кавалку (pravapis.py).

    python -X utf8 -m unittest discover -s tests
"""
import contextlib
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "core"))

from belloc import pravapis  # noqa: E402

# Прыклады — з тэксту саміх Правілаў: тое, што шаблон мусіць назваць, і тое, што не.
EXAMPLES = {
    "падвоеныя": (["Ганна", "Жанна", "Мекка", "Наталля"], ["Ала", "Ніца", "Адэса"]),
    "-е на канцы": (["Мерыме", "Душанбе"], ["Мерымэ", "Душанбэ", "Філе", "Піке"]),
    "іа/іо": (["Адрыана", "Біолаг"], ["Марыя", "Іосіф", "Іаан"]),
    "й": (["Майер"], ["Драйзер", "Кландайк", "Маер"]),
    # § 19 п. 1: пасля л, с, ц, дз, н, з ь правільны — шаблон іх не называе
    "ь раздзяляльны": (["Бьорн", "Мурьета", "Дьюк", "Мьюр"],
                       ["Гарыбальдзі", "Мюлер", "Б’ёрн", "Тэнардзье", "Карбюзье", "Нью-Ёрк",
                        "Жульен", "Месье", "Мацьё", "Ільюшын", "Дзьюі", "Тэньер"]),
    "-дт": (["Гумбальдт"], ["Гумбальт", "Шміт"]),
    "Ў на пачатку": (["Ўрал", "Джо Ўайлд"], ["Урал", "Узда"]),
    "часціцы": (["Людвіг ван Бетховен", "Лопэ дэ Вега", "Ла-Манш"],
                ["Ванда", "Дарэмна", "Імунітэт да X", "Схільнасць да …"]),
    "аль-, эд-": (["Амад эд-Дзін", "Махамед эль-Куні"], ["Альбіна", "Эдуард"]),
    "Мак-, Ібн": (["Мак-Кінлі", "Ібн Сіна", "Д’Артаньян", "Д'Артаньян", "О’Генры"],
                  ["Макбет", "Санта", "Пад’ёмны Мост", "Д'ябал", "Д’ябальская Вежа",
                   "Нью-Авалон", "Сент-Айвз", "Сан-Францыска", "Санкт-Пецярбург", "Сен-Мішэль",
                   "Тэр-Петрасян"]),
}


def ids(word):
    return [tid for tid, _, _ in pravapis.check(word)]


class ExcerptTest(unittest.TestCase):
    def test_point_only(self):
        text = pravapis.excerpt("12.7")
        self.assertTrue(text.startswith("### § 12."))
        self.assertIn("7. Зычныя д, т або дз, ц", text)
        self.assertNotIn("6. ", text)
        self.assertLess(len(text.split("\n")), 10)

    def test_last_point_of_paragraph_stops_at_next_paragraph(self):
        text = pravapis.excerpt("17.3")
        self.assertIn("Наталля", text)
        self.assertNotIn("§ 18", text)

    def test_whole_paragraph_and_punctuation(self):
        self.assertIn("5. ", pravapis.excerpt("§12"))
        self.assertTrue(pravapis.excerpt("64.1").startswith("### § 64."))

    def test_no_chapter_headings_or_footnotes(self):
        text = pravapis.excerpt("41")
        self.assertNotIn("[^fn-", text)
        self.assertNotIn("## ГЛАВА", pravapis.excerpt("17"))

    def test_refs(self):
        for ref in ("12", "12.7", "§12.7", "§ 12.7"):
            self.assertTrue(pravapis.exists(ref), ref)
        for ref in ("12.9", "99", "12a", "", "§", "12.0", "0", "pravapis:§12.7"):
            self.assertFalse(pravapis.exists(ref), ref)
        self.assertEqual(pravapis.label("12"), "§ 12")
        self.assertEqual(pravapis.label("§12.7"), "§ 12 п. 7")
        with self.assertRaises(ValueError):
            pravapis.excerpt("12.9")
        with self.assertRaises(ValueError):
            pravapis.excerpt("99")

    def test_every_trigger_ref_exists(self):
        for tid, _, refs, _ in pravapis.TRIGGERS:
            for ref in refs:
                self.assertTrue(pravapis.exists(ref), f"{tid}: {ref}")


class TriggerTest(unittest.TestCase):
    def test_every_trigger_has_examples(self):
        self.assertEqual(set(EXAMPLES), {tid for tid, *_ in pravapis.TRIGGERS})

    def test_de_te_is_not_a_trigger(self):
        # § 12 п. 7 — «па слоўніку»; на гульнях 115 спрацаванняў, 0 памылак
        for word in ("Дэвід", "Тэрэза", "Дэфо", "Сюжэт", "Кратэр", "Аль-Ды"):
            self.assertNotIn("12.7", [r for _, refs, _ in pravapis.check(word) for r in refs], word)

    def test_examples(self):
        for tid, (yes, no) in EXAMPLES.items():
            for word in yes:
                self.assertIn(tid, ids(word), f"{tid} мусіць спрацаваць на «{word}»")
            for word in no:
                self.assertNotIn(tid, ids(word), f"{tid} не мусіць спрацаваць на «{word}»")

    def test_run(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(pravapis.run(["Аль-Ды"], short=True), 0)
            self.assertEqual(pravapis.run(["12.9"]), 1)
        text = out.getvalue()
        self.assertIn("§ 25 п. 2", text)
        self.assertNotIn("донжуан", text)             # --short: без тэксту пункта



if __name__ == "__main__":
    unittest.main()
