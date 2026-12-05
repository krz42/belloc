"""Пераклад дакумента: праверка пары «арыгінал — пераклад» і пары для лінтэра.

Пераклад — той жа Markdown з пазнакамі блокаў (гл. documents), без якароў.
Праверкі (check):

  памылкі     — блок арыгінала без перакладу, лішні блок, іншы парадак;
                пусты пераклад; іншы від блока (загаловак іншага ўзроўню,
                выява, табліца, цытата); зноска арыгінала не перакладзена;
                зноска, якой няма ў арыгінале, без «Зноска перакладчыка»;
                пры некалькіх відах зносак у кнізе — зноска без сваёй меткі;
                праблемы самога файла (documents.problems: зноскі, alt выяў)
  папярэджанні — арыгінал змяніўся пасля перакладу (хэш у пазнацы);
                тэкст скапіяваны з арыгінала без перакладу

pairs() дае пары тэксту для лінтэра belloc: блокі і зноскі — пары
(арыгінал → пераклад, з праверкай гласарыя), зноскі перакладчыка — асобна.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from belloc.documents import NOTE_MARKS, Block, note_kind, problems

HASH_LEN = 8


@dataclass
class Finding:
    level: str        # error | warning
    block: str        # ідэнтыфікатар блока (або «» для ўсяго файла)
    message: str

    def __str__(self):
        where = f"{self.block}: " if self.block else ""
        return f"{where}{self.message}"


def short_hash(block: Block) -> str:
    return block.hash[:HASH_LEN]


def skeleton(source: list[Block]) -> list[Block]:
    """Нарыхтоўка перакладу: тыя ж блокі з хэшам арыгінала, тэкст пусты."""
    return [Block(b.id, "", "", [], 0, short_hash(b)) for b in source]


def stamp(source: list[Block], translation: list[Block]) -> int:
    """Ставіць у пазнакі перакладу хэш арыгінала (пасля праверкі блока).

    Вяртае колькасць зменаў. Хэш ставіцца толькі перакладзеным блокам.
    """
    by_id = {b.id: b for b in source}
    changed = 0
    for t in translation:
        s = by_id.get(t.id)
        if s is not None and (t.body or t.notes) and t.src_hash != short_hash(s):
            t.src_hash = short_hash(s)
            changed += 1
    return changed


def _kind_signature(b: Block) -> tuple:
    if b.kind == "heading":
        return ("heading", b.level)
    return (b.kind,)


def _has_letters(text: str) -> bool:
    return any(ch.isalpha() for ch in text)


def check(source: list[Block], translation: list[Block],
          kinds: dict[str, str] | None = None, marks: dict[str, str] | None = None) -> list[Finding]:
    """Праверкі пары. kinds — від зноскі арыгінала па метцы (па змаўчанні аўтарская),
    marks — меткі відаў («Зноска перакладчыка» …), можна задаць свае."""
    kinds = kinds or {}
    marks = {**NOTE_MARKS, **(marks or {})}
    out: list[Finding] = []
    src_ids = [b.id for b in source]
    dst_ids = [b.id for b in translation]
    src_by_id = {b.id: b for b in source}
    for i in [x for x in src_ids if x not in set(dst_ids)]:
        out.append(Finding("error", i, "няма перакладу блока"))
    for i in [x for x in dst_ids if x not in src_by_id]:
        out.append(Finding("error", i, "блока няма ў арыгінале"))
    common = [x for x in dst_ids if x in src_by_id]
    if common != [x for x in src_ids if x in set(dst_ids)]:
        out.append(Finding("error", "", "блокі перакладу ідуць не ў парадку арыгінала"))

    # колькі відаў зносак у арыгінале: калі больш за адзін, кожная мае сваю метку
    src_kinds = {kinds.get(n.label, "author") for b in source for n in b.notes}
    for t in translation:
        s = src_by_id.get(t.id)
        if s is None:
            continue
        if not t.body and s.body:
            out.append(Finding("error", t.id, "пусты пераклад"))
            continue
        if t.body and s.body and _kind_signature(t) != _kind_signature(s):
            out.append(Finding("error", t.id, f"від блока «{' '.join(map(str, _kind_signature(t)))}», "
                                              f"а ў арыгінале «{' '.join(map(str, _kind_signature(s)))}»"))
        dst_notes = {n.label: n for n in t.notes}
        for n in s.notes:
            if n.label not in dst_notes:
                out.append(Finding("error", t.id, f"зноска арыгінала [^{n.label}] не перакладзена"))
                continue
            kind = kinds.get(n.label, "author")
            mark = marks.get(kind)
            if len(src_kinds) > 1 and mark and not dst_notes[n.label].text.startswith(mark):
                out.append(Finding("error", t.id, f"зноска [^{n.label}] мусіць пачынацца з «{mark}»"))
        src_labels = {n.label for n in s.notes}
        for n in t.notes:
            if n.label not in src_labels and note_kind(n.text, marks) != "translator":
                out.append(Finding("error", t.id, f"зноска [^{n.label}] не з арыгінала — "
                                                  f"пачні яе з «{marks['translator']}»"))
        if t.src_hash and t.src_hash != short_hash(s):
            out.append(Finding("warning", t.id, "арыгінал змяніўся пасля перакладу — правер блок"))
        if t.body and t.text == s.text and _has_letters(s.text) and s.kind != "image":
            out.append(Finding("warning", t.id, "тэкст арыгінала без перакладу"))
    for msg in problems(translation):
        block, _, text = msg.partition(": ")
        out.append(Finding("error", block, text))
    return out


def pairs(source: list[Block], translation: list[Block], unit: str = "") -> tuple[dict, dict]:
    """(пары арыгінал → пераклад, зноскі перакладчыка {ключ → тэкст}) для лінтэра.

    Аднолькавы тэкст арыгінала ў некалькіх блоках бярэцца адзін раз.
    """
    src_by_id = {b.id: b for b in source}
    paired: dict[str, str] = {}
    mono: dict[str, str] = {}
    prefix = f"{unit}/" if unit else ""
    for t in translation:
        s = src_by_id.get(t.id)
        if s is None:
            continue
        if t.body and s.body:
            src_text, dst_text = s.text, t.text
            if s.kind == "image":
                src_text, dst_text = s.image[0] or s.image[1], t.image[0] if t.image else t.text
            if src_text and dst_text:
                paired.setdefault(src_text, dst_text)
        src_notes = {n.label: n for n in s.notes}
        for n in t.notes:
            if n.label in src_notes and src_notes[n.label].text:
                paired.setdefault(_plain_note(src_notes[n.label].text), _plain_note(n.text))
            elif n.text:
                mono[f"{prefix}{t.id}/^{n.label}"] = _plain_note(n.text)
    return paired, mono


def _plain_note(text: str) -> str:
    from belloc.documents import plain
    return plain(re.sub(r"\s*\n\s*", " ", text))
