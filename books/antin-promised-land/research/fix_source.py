"""Вычытка local/books/antin-promised-land/source/_all.md пасля `book extract` (EPUB Gutenberg #20885).

    python -X utf8 books/antin-promised-land/research/fix_source.py local/books/antin-promised-land/source/_all.md

Што робіць (тэксту кнігі ў скрыпце няма — толькі структура выдання Gutenberg):
- выкідае шапку і ліцэнзію Gutenberg, заўвагу транскрыптара, спіс выпраўленых апячатак, калафон,
  старонкі-абгорткі выяў («back»), паўторныя тытулы, выходныя даныя, лагатып выдавецтва,
  змест і спіс ілюстрацый (зборка робіць свой змест);
- «CHAPTER I» + «WITHIN THE PALE» → адзін загаловак «# I. Within the Pale» (назва — са зместу);
  уступ, падзякі, слоўнік — «# …» (назвы са зместу), «KEY TO PRONUNCIATION» — «## …»;
- прысвячэнне — курсіўны абзац;
- подпіс пад выявай (асобны блок «…ToList») — у той жа блок, што выява;
- зноскі «[1]» + блок «FOOTNOTES:» → Markdown-зноска [^1] у тым блоку, дзе спасылка;
- нумары блокаў p1… нанова, якар у крыніцы застаецца.
Ідэмпатэнтнасці няма: запускаць на свежым _all.md (пасля `book extract`).
"""
import re
import sys

path = sys.argv[1]
text = open(path, encoding="utf-8").read()
BLOCK = re.compile(r"<!-- p\d+: (.*?) -->\n\n(.*?)(?=\n\n<!-- p|\s*\Z)", re.S)
blocks = [[a, t.strip()] for a, t in BLOCK.findall(text)]
texts = [t for _, t in blocks]


def find(pred, start=0):
    for i in range(start, len(blocks)):
        if pred(blocks[i][1]):
            return i
    raise SystemExit(f"не знойдзена пасля блока {start}")


# ---- межы: ад першага тытула да апошняга артыкула слоўніка
first = find(lambda t: t.startswith("# "))
gloss = find(lambda t: t.startswith("###") and t.upper().startswith("### GLOSSARY"))
end = find(lambda t: t.startswith("#####"), gloss)          # калафон пасля слоўніка
contents = find(lambda t: t.startswith("### CONTENTS"))
table = blocks[contents + 1][1]
assert table.startswith("|"), table[:40]
titles = {}                                                  # «I» → «Within the Pale»; «» → [Introduction, …]
extra = []
for row in table.splitlines()[:1] + table.splitlines()[2:]:
    cells = [c.strip() for c in row.strip("|").split("|")]
    if cells[0]:
        titles[cells[0].rstrip(".")] = cells[1]
    else:
        extra.append(cells[1])
intro_t, ack_t, gloss_t = extra
illus = find(lambda t: t.startswith("### ILLUSTRATIONS"))
intro = find(lambda t: t.startswith("### INTRODUCTION"))

out = []
i = first
keep_title = False
while i < end:
    anchor, t = blocks[i]
    t = re.sub(r"ToC$", "", t)
    if i == first:                                           # тытул — у зборцы свой
        i += 1
        continue
    if first < i < intro and not t.startswith("!["):
        if t.startswith("### ") and i < contents:            # прысвячэнне — адзіны h3 да зместу
            out.append([anchor, "*" + t.lstrip("# ").strip() + "*"])
        i += 1                                               # тытул, выходныя, змест, ілюстрацыі
        continue
    if first < i < intro and "logo" in t:                    # лагатып выдавецтва
        i += 1
        continue
    if t.startswith("![") and i + 1 < end and blocks[i + 1][1].endswith("ToList"):
        alt = re.match(r"!\[([^\]]*)\]", t).group(1).replace("--", "—")
        t = re.sub(r"!\[[^\]]*\]", f"![{alt}]", t) + " " + alt
        out.append([anchor, t])
        i += 2
        continue
    if t.startswith("# "):                                   # паўторны тытул перад главай I
        i += 1
        continue
    m = re.match(r"### CHAPTER ([IVXL]+)$", t)
    if m:
        nxt = blocks[i + 1][1]
        assert nxt.startswith("#### "), nxt[:40]
        out.append([anchor, f"# {m.group(1)}. {titles[m.group(1)]}"])
        i += 2
        continue
    if t.startswith("### INTRODUCTION"):
        t = "# " + intro_t
    elif t.startswith("### ACKNOWLEDGEMENTS"):
        t = "# " + ack_t
    elif t.startswith("### GLOSSARY"):
        t = "# " + gloss_t
    elif t.startswith("#### KEY TO PRONUNCIATION"):
        t = "## Key to Pronunciation"
    elif t.startswith("#### FOOTNOTES"):
        i += 1
        continue
    fm = re.match(r"\[(\d+)\] (.*)", t, re.S)
    if fm:                                                   # азначэнне зноскі → у блок са спасылкай
        n = fm.group(1)
        for k in range(len(out) - 1, -1, -1):
            if f"[{n}]" in out[k][1]:
                out[k][1] = out[k][1].replace(f"[{n}]", f"[^{n}]", 1) + f"\n\n[^{n}]: {fm.group(2)}"
                break
        else:
            raise SystemExit(f"няма спасылкі на зноску {n}")
        i += 1
        continue
    out.append([anchor, t])
    i += 1

bad = [t[:60] for _, t in out if t.endswith(("ToC", "ToList")) or t == "back" or "Gutenberg" in t]
if bad:
    raise SystemExit(f"засталося службовае: {bad}")
res = "".join(f"<!-- p{k}: {a} -->\n\n{t}\n\n" for k, (a, t) in enumerate(out, 1))
open(path, "w", encoding="utf-8", newline="\n").write(res)
heads = [(k, t) for k, (_, t) in enumerate(out, 1) if t.startswith("# ")]
print(f"ok: {len(blocks)} → {len(out)} блокаў")
for k, t in heads:
    print(f"  p{k}: {t}")
