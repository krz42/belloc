"""Чытальнікі: файл або старонка ў сеціве → блокі арыгінала.

Кожны фармат — асобны модуль з функцыяй `read(path, **opts) -> Source`, як
рухавікі ў engines/. Вынік — плынь блокаў з якарамі (старонкі PDF, шлях да
элемента), выявы для `images/` і метаданыя, калі файл іх мае.

    pdf   — тэкставы пласт (pdfminer.six), OCR праз Tesseract для старонак без яго
    epub  — XHTML па парадку spine, зноскі EPUB 3 (noteref / footnote)
    docx  — абзацы, загалоўкі, зноскі, выявы з апісаннем
    html  — файл .html / .htm
    url   — галоўны тэкст старонкі (trafilatura), без меню і рэкламы
    md, txt

Залежнасці — у extra `documents` (pypdf, pdfminer.six, trafilatura); EPUB,
DOCX, HTML, Markdown чытаюцца без іх. Вынік чытальніка — чарнавік: тэкставы
пласт сканаў (асабліва з OCR) трэба зверыць з выявамі старонак.

Ідэнтыфікатары блокаў тут скразныя (p1, p2…); на часткі кніга дзеліцца пазней.
"""
from __future__ import annotations

import importlib
import os
import re
import unicodedata
from dataclasses import dataclass, field

from belloc.documents import Block

READERS = {
    ".pdf": "pdf", ".epub": "epub", ".docx": "docx", ".html": "html", ".htm": "html",
    ".xhtml": "html", ".md": "text", ".markdown": "text", ".txt": "text",
}


@dataclass
class Source:
    blocks: list[Block]
    images: dict[str, bytes] = field(default_factory=dict)   # імя ў images/ → байты
    meta: dict[str, str] = field(default_factory=dict)       # title, author, language
    pages: dict[int, str] = field(default_factory=dict)      # PDF: нумар → як вынята («text», «ocr», «empty»)


def reader_for(path: str) -> str:
    if re.match(r"https?://", path):
        return "url"
    ext = os.path.splitext(path)[1].lower()
    if ext not in READERS:
        raise ValueError(f"невядомы фармат «{ext or path}»: {', '.join(sorted(READERS))}")
    return READERS[ext]


def read(path: str, **opts) -> Source:
    """Чытае файл (ці URL) любым падыходным чытальнікам."""
    name = reader_for(path)
    module = importlib.import_module(f"belloc.documents.readers.{name}")
    src = module.read(path, **opts)
    renumber(src.blocks)
    return src


def renumber(blocks: list[Block], start: int = 1):
    """Скразныя ідэнтыфікатары p1, p2…; меткі зносак не мяняюцца."""
    for i, b in enumerate(blocks, start):
        b.id = f"p{i}"


# ---------------------------------------------------------------- кірунак пісьма

RTL_RANGES = ((0x0590, 0x08FF), (0xFB1D, 0xFDFF), (0xFE70, 0xFEFF))
MIRROR = str.maketrans("()[]{}<>«»", ")(][}{><»«")


def is_rtl_char(ch: str) -> bool:
    o = ord(ch)
    return any(a <= o <= b for a, b in RTL_RANGES)


def is_rtl(text: str) -> bool:
    """Ці больш у радку літар пісьменстваў справа налева, чым астатніх."""
    rtl = sum(1 for ch in text if is_rtl_char(ch))
    ltr = sum(1 for ch in text if ch.isalpha() and not is_rtl_char(ch))
    return rtl > ltr


def visual_to_logical(visual: str) -> str:
    """Радок справа налева, сабраны па x злева направа → парадак чытання.

    Увесь радок перагортваецца, дужкі люструюцца, а ўкладкі злева направа
    (лічбы, лацінка: 1927, Minsk) вяртаюцца ў свой парадак.
    """
    s = visual[::-1].translate(MIRROR)
    # укладка — некалькі слоў запар (New York, 5 May 1927): вяртаецца цэлай
    return LTR_RUN_RE.sub(lambda m: m.group()[::-1], s)


_LTR = r"0-9A-Za-zÀ-ɏЀ-ӿ"
_LTR_WORD = rf"[{_LTR}](?:[{_LTR}.,:/%\-]*[{_LTR}])?"
LTR_RUN_RE = re.compile(rf"{_LTR_WORD}(?:\s+{_LTR_WORD})*")


def clean(text: str) -> str:
    """NFC, без кіравальных знакаў bidi і мяккіх пераносаў, адзін прабел."""
    text = unicodedata.normalize("NFC", text)
    text = re.sub("[‎‏‪-‮⁦-⁩­]", "", text)
    return re.sub(r"[ \t ]+", " ", text).strip()


def join_lines(lines: list[str]) -> str:
    """Радкі абзаца → адзін радок; перанос «сло-\\nва» складваецца."""
    out = ""
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if out.endswith("-") and line[:1].islower() and out[-2:-1].isalpha():
            out = out[:-1] + line
        else:
            out = f"{out} {line}" if out else line
    return out
