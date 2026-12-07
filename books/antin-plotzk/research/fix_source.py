"""Вычытка local/books/antin-plotzk/source/_all.md пасля `book extract` (OCR Tesseract).

Скан Google без тэкставага пласта: OCR дае радок або кавалак старонкі на блок, нумары старонак,
службовы тэкст Google і штампы бібліятэк. Абзацы і словы зверае з транскрыпцыяй таго ж выдання
1899 г. на Project Gutenberg (#20638, вычытаная людзьмі); старонка блока — з OCR.

    python -X utf8 books/antin-plotzk/research/fix_source.py local/books/antin-plotzk/source/_all.md ФАЙЛ.txt

ФАЙЛ.txt — https://www.gutenberg.org/cache/epub/20638/pg20638.txt (у рэпазіторый не трапляе).
Скрыпт правярае, што кожны абзац Gutenberg супадае з OCR (падабенства слоў ≥ 0.85), і
перапісвае _all.md: прысвячэнне, тры загалоўкі, абзацы з пазнакай старонкі PDF, дзе абзац пачынаецца.
"""
import difflib
import re
import sys

src_path, ref_path = sys.argv[1], sys.argv[2]
ocr = open(src_path, encoding="utf-8").read()
ref = open(ref_path, encoding="utf-8").read().replace("\r", "")

# ---- OCR: плынь слоў з нумарам старонкі PDF
BLOCK = re.compile(r"<!-- p\d+: (\d+) -->\n\n(.*?)(?=\n\n<!-- p|\s*\Z)", re.S)
words, pages = [], []
for page, text in BLOCK.findall(ocr):
    for w in text.split():
        words.append(w)
        pages.append(int(page))


def norm(w: str) -> str:
    return re.sub(r"[^a-z]", "", w.lower())


# ---- Gutenberg: абзацы ад FOREWORD да канца тэксту
body = ref.split("*** START OF", 1)[1].split("*** END OF", 1)[0]
body = body[body.index("\nFOREWORD\n"):]
paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", body) if p.strip()]


def typo(s: str) -> str:
    """Тыпаграфіка выдання: працяжнік, двукоссі, апостраф; _курсіў_ → *курсіў*."""
    s = s.replace("--", "—")
    s = re.sub(r"_([^_]+)_", r"*\1*", s)
    s = re.sub(r'(^|[\s(—\[])"', r"\1“", s)
    s = s.replace('"', "”")
    s = re.sub(r"(\w)'(\w)", r"\1’\2", s)
    s = re.sub(r"(^|[\s(—])'", r"\1‘", s)
    s = s.replace("'", "’")
    return s


ow = [norm(w) for w in words]
rw, starts = [], []
for p in paras:
    starts.append(len(rw))
    rw += [norm(w) for w in p.split()]

sm = difflib.SequenceMatcher(None, rw, ow, autojunk=False)
r2o = {}
for a, b, n in sm.get_matching_blocks():
    for k in range(n):
        r2o[a + k] = b + k


def page_of(i: int) -> int:
    for j in range(i, i + 40):
        if j in r2o:
            return pages[r2o[j]]
    raise SystemExit(f"абзац без адпаведнасці ў OCR: слова {i}")


HEADINGS = {"FOREWORD": "# Foreword", "PREFATORY": "# Prefatory", "FROM PLOTZK TO BOSTON.": "# From Plotzk to Boston"}
out, bad = [], []
for k, (p, st) in enumerate(zip(paras, starts)):
    end = starts[k + 1] if k + 1 < len(paras) else len(rw)
    seg = rw[st:end]
    hit = sum(1 for i in range(st, end) if i in r2o)
    if len(seg) > 3 and hit / len(seg) < 0.85:
        bad.append((k, round(hit / len(seg), 2), p[:60]))
    text = HEADINGS.get(p, typo(p))
    out.append((page_of(st), text))
    if p == "FOREWORD":   # прысвячэнне — блок OCR са старонкі 9 PDF, перад прадмовай
        ded = [t for pg, t in BLOCK.findall(ocr) if pg == "9"]
        assert len(ded) == 1, ded
        out.insert(len(out) - 1, (9, f"*{ded[0].strip()}*"))
if bad:
    raise SystemExit(f"абзацы не супалі з OCR: {bad}")

res = "".join(f"<!-- p{i}: {pg} -->\n\n{t}\n\n" for i, (pg, t) in enumerate(out, 1))
open(src_path, "w", encoding="utf-8", newline="\n").write(res)
print(f"ok: {len(out)} блокаў, {len(words)} слоў OCR, {len(rw)} слоў Gutenberg, падабенства {sm.ratio():.3f}")
