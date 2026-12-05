"""Ці пакрывае шрыфт беларускі тэкст: літары, двукоссі, працяжнікі, апостраф, №.

Шрыфт без «ў», «’» ці «»» дасць у вёрстцы квадраты або чужы шрыфт замест літары,
а заўважаюць гэта ўжо ў гатовай кнізе ці гульні. Праверка — да вёрсткі, на файлах:

    python -X utf8 -m belloc font-coverage ШРЫФТ|ПАПКА …
    python -X utf8 -m belloc font-coverage fonts/ --text tekst.md     # + усе знакі тэксту
    python -X utf8 -m belloc font-coverage fonts/ --script he         # + іўрыт

Код 1, калі хоць аднаму шрыфту чагосьці не хапае. Патрабуе fonttools.
"""
from __future__ import annotations

import glob
import os
import unicodedata

from .ttf_glyphs import BEL_ALPHABET

# Акрамя літар: апострафы, двукоссі «ёлачкі» і „лапкі“, працяжнік і злучок,
# шматкроп'е, №, непарыўны прабел (U+00A0: «у Мінску», «1927 г.»)
BELARUSIAN = (BEL_ALPHABET + "'" + "«»„“" + "—–" + "…" + "№" + "\u00a0"
              + "0123456789" + ".,:;!?()[]-/%*")

SCRIPTS = {
    "he": "".join(chr(c) for c in range(0x05D0, 0x05EB)),          # іўрыт: א–ת
    "pl": "ĄĆĘŁŃÓŚŹŻąćęłńóśźż",
    "lt": "ĄČĘĖĮŠŲŪŽąčęėįšųūž",
    "lacinka": "ĆČŁŃŚŠŬŹŽćčłńśšŭźž",                                 # беларуская лацінка
    "de": "ÄÖÜäöüß",
    "uk": "ҐЄЇґєї",
}


def text_chars(paths: list[str]) -> str:
    """Усе знакі тэкстаў, акрамя прабельных і кіравальных (\\n, \\t, BOM)."""
    chars = set()
    for path in paths:
        with open(path, encoding="utf-8") as f:
            chars |= set(f.read())
    keep = {c for c in chars if unicodedata.category(c)[0] != "C" and (not c.isspace() or c == "\u00a0")}
    return "".join(sorted(keep))


def required(scripts: list[str] = (), texts: list[str] = ()) -> str:
    unknown = [s for s in scripts if s not in SCRIPTS]
    if unknown:
        raise SystemExit(f"невядомае пісьменства: {', '.join(unknown)}; ёсць: {', '.join(SCRIPTS)}")
    chars = set(BELARUSIAN)
    for s in scripts:
        chars |= set(SCRIPTS[s])
    chars |= set(text_chars(list(texts)))
    return "".join(sorted(chars))


def missing(path: str, chars: str) -> str:
    from fontTools.ttLib import TTFont

    with TTFont(path, lazy=True) as font:      # інакш файл застаецца адкрытым (Windows яго блакуе)
        cmap = font.getBestCmap() or {}
    return "".join(c for c in chars if ord(c) not in cmap)


def show(chars: str) -> str:
    """Знакі для справаздачы: нябачныя — кодам (U+00A0)."""
    return " ".join(c if c.strip() else f"U+{ord(c):04X}" for c in chars)


def font_files(paths: list[str]) -> list[str]:
    out = []
    for p in paths:
        if os.path.isdir(p):
            out += sorted(glob.glob(os.path.join(p, "*.ttf")) + glob.glob(os.path.join(p, "*.otf")))
        else:
            out.append(p)
    if not out:
        raise SystemExit(f"шрыфтоў не знойдзена: {', '.join(paths)}")
    return out


def run(paths: list[str], scripts: list[str], texts: list[str]) -> int:
    chars = required(scripts, texts)
    files, bad = font_files(paths), 0
    for path in files:
        lack = missing(path, chars)
        name = os.path.basename(path)
        if lack:
            bad += 1
            print(f"  {name}: няма {show(lack)}")
        else:
            print(f"  {name}: усё ёсць")
    print(f"шрыфтоў {len(files)}, з недахопам {bad}; знакаў правераны {len(chars)}")
    return 1 if bad else 0
