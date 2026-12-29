"""payload, apply, restore, installed: наш пераклад → беларускі EPUB."""
from __future__ import annotations

import html
import os
import posixpath

from ... import tables
from ...config import Loc, neural
from ...payload import asset
from . import xhtml
from .common import SECTION, original, known, output, read
from .container import GENERATOR, Changes, Container, uid

NOTES, ABOUT = "belloc-notes.xhtml", "belloc-about.xhtml"
NEURAL = "Нейрапераклад: тэкст перакладзены моўнай мадэллю, чалавекам цалкам не вычытаны."


def payload(loc: Loc) -> dict:
    s = loc.section(SECTION)
    p = {SECTION: s, "source_lang": loc.source_lang, "credits": loc.raw.get("credits", ""),
         "blocks": known(loc)}               # ключы і хэшы ўсіх абзацаў — па іх apply пазнае свае
    if s.get("cover"):
        p["assets"] = [s["cover"]]
    return p


def check_path(payload: dict) -> str:
    return payload[SECTION]["file"]


def _page(box: Container, title: str, body: str) -> str:
    """Свая старонка кнігі: XHTML, які чытаецца і ў EPUB 2, і ў EPUB 3."""
    lang = ' lang="be"' if box.epub3 else ""
    kind = "<!DOCTYPE html>" if box.epub3 else ('<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" '
                                                '"http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">')
    return (f'<?xml version="1.0" encoding="utf-8"?>\n{kind}\n<html xmlns="http://www.w3.org/1999/xhtml" '
            f'xml:lang="be"{lang}><head><title>{html.escape(title)}</title></head><body>{body}</body></html>\n')


def _about(box: Container, s: dict, credits: str) -> str:
    source = ", ".join(x for x in (box.meta("creator"), box.meta("title")) if x)
    lines = [f"<h1>{html.escape(s.get('title') or box.meta('title'))}</h1>"]
    lines += [f"<p>{html.escape(x)}</p>" for x in (
        s.get("author"), f"Арыгінал: {source}" if source else "", NEURAL if neural(credits) else "", credits) if x]
    return _page(box, "Пра пераклад", "".join(lines))


class _Notes:
    """Зноскі перакладчыка: нумар у тэксце ↔ запіс у раздзеле ў канцы кнігі."""

    def __init__(self, box: Container):
        self.box, self.items = box, []
        self.path = posixpath.join(posixpath.dirname(box.opf), NOTES)

    def add(self, file: str, text: str) -> str:
        n = len(self.items) + 1
        self.items.append((file, text))
        kind = ' xmlns:epub="http://www.idpf.org/2007/ops" epub:type="noteref"' if self.box.epub3 else ""
        href = posixpath.relpath(self.path, posixpath.dirname(file) or ".")
        return f'<sup><a{kind} id="belloc-ref{n}" href="{html.escape(href)}#belloc-note{n}">{n}</a></sup>'

    def page(self) -> tuple[str, str] | None:
        if not self.items:
            return None
        rows = []
        for n, (file, text) in enumerate(self.items, 1):
            back = html.escape(posixpath.relpath(file, posixpath.dirname(self.path) or "."))
            rows.append(f'<p id="belloc-note{n}">{n}. {text} <a href="{back}#belloc-ref{n}">↩</a></p>')
        return NOTES, _page(self.box, "Зноскі перакладчыка", "<h2>Зноскі перакладчыка</h2>" + "".join(rows))


def _localize(raw: bytes, title: str, source_lang: str, epub3: bool) -> list:
    """Мова, напрамак і назва старонкі."""
    out = []
    for n in xhtml.parse(raw).walk():
        if n.tag == "title" and n.close > n.inner:
            out.append((n.inner, n.close, html.escape(title).encode()))
            continue
        if n.tag == "meta" and n.attrs.get("name") in (*GENERATOR, "dtb:uid"):
            out.append((n.start, n.end, b""))
            continue
        old = tag = raw[n.start:n.inner].decode("utf-8")
        for a in ("xml:lang", "lang"):
            if n.attrs.get(a, "").split("-")[0].lower() == source_lang or n.tag == "html" and a in n.attrs:
                tag = xhtml.set_attr(tag, a, "be")
        if n.tag in ("html", "body") and n.attrs.get("dir") == "rtl":
            tag = xhtml.set_attr(tag, "dir", "ltr")
        if n.tag == "html":
            for a in ("xml:lang", *(["lang"] if epub3 else [])):
                if a not in n.attrs:
                    tag = tag[:5] + f' {a}="be"' + tag[5:]
        if tag != old:
            out.append((n.start, n.inner, tag.encode()))
    return out


def apply(game_dir: str, payload: dict, out: str | None = None, log=print) -> dict:
    s, credits = payload[SECTION], payload.get("credits", "")
    book = read(game_dir, s, payload["blocks"])
    box, strings = book.box, payload["strings"]
    hashes = {(t, k): h for t, k, h in payload["blocks"]}
    notes, titles, errors = _Notes(box), {}, []
    segments: dict[int, list] = {}          # id(кавалак) → [пераклад, {тэг малюнка: пераклад alt}]
    done = stale = 0
    for r in book.rows:
        bel = strings.get(r.table, {}).get(r.key, "")
        if not bel.strip():
            continue
        if hashes.get((r.table, r.key)) != tables.src_hash(r.text):
            stale += 1                       # арыгінал змяніўся пасля перакладу
            continue
        done += 1
        if r.segment:
            pair = segments.setdefault(id(r.segment), ["", {}])
            if r.alt:
                pair[1][r.alt.code] = xhtml.plain(bel)
            else:
                pair[0] = (bel, f"{r.table}/{r.key}")
        if not r.alt:
            titles.setdefault(xhtml.plain(r.text), xhtml.plain(bel))
    title = s.get("title") or box.meta("title")
    titles.setdefault(box.meta("title"), title)
    ch = Changes(title, s.get("author", ""), credits, uid(payload.get("game_id", "")), book.gone)
    for f, page in book.pages.items():
        if f in book.gone.files:
            continue
        raw, changes = box.raw(f), list(page.removed)
        for seg in page.segments:
            bel, alts = segments.get(id(seg), ["", {}])
            codes = dict(seg.codes)
            for a in seg.alts:
                if a.code in alts:
                    tag = raw[a.start:a.inner].decode("utf-8")
                    new = xhtml.set_attr(tag, "alt", alts[a.code])
                    codes[a.code] = (codes[a.code][0].replace(tag, new, 1), "")
                    changes.append((a.start, a.inner, new.encode()))
            if bel:
                try:
                    text = xhtml.render(bel[0], codes, lambda t, f=f: notes.add(f, t))
                    changes.append((seg.start, seg.end, (seg.anchors + text).encode()))
                except xhtml.Broken as e:
                    errors.append(f"{bel[1]}: {e}")
        ch.files[f] = changes + _localize(raw, title, payload.get("source_lang", ""), box.epub3)
    if errors:
        raise SystemExit("разметка перакладу не супадае з арыгіналам:\n  " + "\n  ".join(errors))
    for f, labels in book.labels.items():
        ch.files.setdefault(f, []).extend(
            (x.start, x.end, xhtml.escape(titles[x.text]).encode()) for x in labels if x.text in titles)
    ch.first, ch.last = (ABOUT, _about(box, s, credits)), notes.page()
    ch.cover = asset(payload, s["cover"]) if s.get("cover") else None
    dest = output(out or os.path.dirname(original(game_dir, s)), s)
    box.write(dest, ch)
    log(f"запісана {done} з {len(book.rows)} радкоў, зносак {len(notes.items)}: {dest}"
        + (f"; арыгінал змяніўся ў {stale} — `extract` і `sync`" if stale else ""))
    return {"strings": done, "stale": stale}


def restore(game_dir: str, payload: dict, log=print):
    if installed(game_dir, payload):
        os.remove(_result(game_dir, payload))
        log(f"выдалена {_result(game_dir, payload)}")
    else:
        log("  перакладу няма")


def _result(game_dir: str, payload: dict) -> str:
    return output(os.path.dirname(original(game_dir, payload[SECTION])), payload[SECTION])


def installed(game_dir: str, payload: dict) -> bool:
    return os.path.isfile(_result(game_dir, payload))
