"""Ці пакрывае шрыфт беларускі тэкст: літары, двукоссі, працяжнікі, апостраф, №.

Шрыфт без «ў», «’» ці «»» дасць у вёрстцы квадраты або чужы шрыфт замест літары,
а заўважаюць гэта ўжо ў гатовай кнізе ці гульні. Праверка — да вёрсткі, на файлах:

    python -X utf8 -m belloc font-coverage ШРЫФТ|ПАПКА …
    python -X utf8 -m belloc font-coverage fonts/ --text tekst.md     # + усе знакі тэксту
    python -X utf8 -m belloc font-coverage fonts/ --game frostpunk    # + знакі перакладу гульні (bel)
    python -X utf8 -m belloc font-coverage fonts/ --script he         # + іўрыт

Код 1, калі хоць аднаму шрыфту чагосьці не хапае. Патрабуе fonttools.
"""
from __future__ import annotations

import os
import unicodedata

from .ttf_glyphs import BEL_ALPHABET

NBSP, BOM = "\u00a0", "\ufeff"

# Акрамя літар: апострафы, двукоссі «ёлачкі» і „лапкі“, працяжнік і злучок,
# шматкроп'е, №, непарыўны прабел (U+00A0: «у Мінску», «1927 г.»)
BELARUSIAN = (BEL_ALPHABET + "'" + "«»„“" + "—–" + "…" + "№" + NBSP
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
    """Усе знакі тэкстаў, акрамя прабельных, кіравальных (новы радок, таб) і BOM.

    Фарматныя знакі (мяккі перанос U+00AD, ZWJ) застаюцца: вёрстка іх малюе.
    """
    chars = set()
    for path in paths:
        try:
            with open(path, encoding="utf-8-sig") as f:
                chars |= set(f.read())
        except UnicodeDecodeError as e:
            raise SystemExit(f"{path}: не UTF-8 (байт {e.start}) — перакадуйце тэкст у UTF-8")
    keep = {c for c in chars if unicodedata.category(c) != "Cc" and c != BOM
            and (not c.isspace() or c == NBSP)}
    return "".join(sorted(keep))


def game_chars(game: str) -> str:
    """Знакі перакладу гульні — толькі слупок bel (без ключоў, хэшаў і заўваг)."""
    from .. import config, tables

    return "".join(sorted(chr(c) for c in tables.used_chars(config.load(game))))


def required(scripts: list[str] = (), texts: list[str] = (), game: str | None = None) -> str:
    unknown = [s for s in scripts if s not in SCRIPTS]
    if unknown:
        raise SystemExit(f"невядомае пісьменства: {', '.join(unknown)}; ёсць: {', '.join(SCRIPTS)}")
    chars = set(BELARUSIAN)
    for s in scripts:
        chars |= set(SCRIPTS[s])
    chars |= set(text_chars(list(texts)))
    if game:
        chars |= set(game_chars(game))
    return "".join(sorted(chars))


def missing(path: str, chars: str) -> str:
    from fontTools.ttLib import TTFont

    with TTFont(path, lazy=True) as font:      # інакш файл застаецца адкрытым (Windows яго блакуе)
        cmap = font.getBestCmap() or {}
    return "".join(c for c in chars if ord(c) not in cmap)


def show(chars: str) -> str:
    """Знакі для справаздачы: нябачныя (прабелы, мяккі перанос, ZWJ) — кодам (U+00A0)."""
    return " ".join(f"U+{ord(c):04X}" if unicodedata.category(c)[0] in "ZC" else c for c in chars)


def font_files(paths: list[str]) -> list[str]:
    """Файлы шрыфтоў, з падпапкамі; папка без TTF/OTF — памылка (інакш здавалася б, што яе праверылі)."""
    out = []
    for p in paths:
        if os.path.isdir(p):
            found = sorted(os.path.join(d, n) for d, _, names in os.walk(p) for n in names
                           if os.path.splitext(n)[1].lower() in (".ttf", ".otf"))
            if not found:
                raise SystemExit(f"у папцы няма TTF/OTF: {p}")
            out += found
        else:
            out.append(p)
    return out


def run(paths: list[str], scripts: list[str], texts: list[str], game: str | None = None) -> int:
    from fontTools.ttLib import TTLibError

    chars = required(scripts, texts, game)
    files, bad = font_files(paths), 0
    # З падпапкамі імя файла ўжо не адзінае (fonts-orig/a.ttf, fonts-patched/a.ttf):
    # шлях — ад агульнай папкі ўсіх шрыфтоў
    root = os.path.dirname(files[0]) if len(files) == 1 else os.path.commonpath(files)
    for path in files:
        name = os.path.relpath(path, root)
        try:
            lack = missing(path, chars)
        except (OSError, TTLibError) as e:
            bad += 1
            print(f"  {name}: не чытаецца — {e}")
            continue
        if lack:
            bad += 1
            print(f"  {name}: няма {show(lack)}")
        else:
            print(f"  {name}: усё ёсць")
    print(f"шрыфтоў {len(files)}, з недахопам {bad}; знакаў правераны {len(chars)}")
    return 1 if bad else 0
