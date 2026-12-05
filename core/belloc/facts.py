"""Рэестр фактаў: што ў перакладзе трэба было праверыць і што вырашылі.

Месцы, даты, падзеі, асобы, тэрміны: калі рашэнне патрабавала доказаў (карта,
каляндар, даследаванне), яно запісваецца побач з перакладам, каб наступная праўка
не згубіла ні доказ, ні прычыну.

local/<гульня>/facts.json — у local/, бо цытаты бяруцца з арыгінала:

    [{"unit": "<табліца>/<ключ>",          # радок, пра які факт
      "kind": "place|date|event|person|term|other",
      "claim": "…",                         # што сцвярджаецца або пытанне
      "status": "open|probable|confirmed",
      "decision": "…",                      # што зрабілі ў перакладзе
      "sources": ["https://…"],             # для probable і confirmed абавязкова
      "source_quote": "…",                  # неабавязкова: кавалак арыгінала
      "translation_quote": "…"}]            # неабавязкова: кавалак перакладу

Калі цытата больш не знаходзіцца ў сваім тэксце (радок змяніўся), запіс
«састарэлы» — яго трэба пераглядзець; `facts` вяртае код 1.

    python -X utf8 -m belloc facts <гульня>             # усе запісы з кантэкстам, JSON
    python -X utf8 -m belloc facts <гульня> --pending   # без пацверджаных і свежых
"""
from __future__ import annotations

import json
import os
import re
import sys

KINDS = ("place", "date", "event", "person", "term", "other")
STATUSES = ("open", "probable", "confirmed")


def load(path: str) -> list:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise SystemExit(f"{path}: рэестр мусіць быць спісам запісаў")
    return data


def validate(records: list) -> list[str]:
    errors = []
    for i, r in enumerate(records):
        label = r.get("unit", f"#{i}") if isinstance(r, dict) else f"#{i}"
        if not isinstance(r, dict):
            errors.append(f"{label}: запіс мусіць быць аб'ектам")
            continue
        for name in ("unit", "claim"):
            if not isinstance(r.get(name), str) or not r[name].strip():
                errors.append(f"{label}: няма поля {name}")
        if r.get("kind", "other") not in KINDS:
            errors.append(f"{label}: невядомы kind «{r['kind']}»")
        if r.get("status") not in STATUSES:
            errors.append(f"{label}: status мусіць быць {'|'.join(STATUSES)}")
        sources = r.get("sources", [])
        if not isinstance(sources, list) or not all(
                isinstance(u, str) and u.startswith("https://") for u in sources):
            errors.append(f"{label}: sources мусіць быць спісам https-спасылак")
        elif r.get("status") in ("probable", "confirmed") and not sources:
            errors.append(f"{label}: для status {r['status']} патрэбна крыніца")
    return errors


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def review(records: list, units: dict[str, tuple[str, str]], pending: bool = False) -> list[dict]:
    """Запісы з кантэкстам: {**запіс, stale_quotes, source_context, translation_context}.

    units — {unit: (арыгінал, пераклад)}. Запіс пра невядомы unit — састарэлы цалкам
    (радок знік з гульні або перайменаваны).
    """
    out = []
    for r in records:
        src, bel = units.get(r["unit"], (None, None))
        if src is None:
            stale = ["unit"]
        else:
            stale = [name for name, text in (("source_quote", src), ("translation_quote", bel))
                     if r.get(name) and _norm(r[name]) not in _norm(text)]
        if pending and r["status"] == "confirmed" and not stale:
            continue
        out.append({**r, "stale_quotes": stale,
                    "source_context": src or "", "translation_context": bel or ""})
    return out


def table_units(loc) -> dict[str, tuple[str, str]]:
    """Радкі гульні як адзінкі рэестра: «<табліца>/<ключ>» → (арыгінал, пераклад)."""
    from .tables import effective_text, load_all
    return {f"{table}/{r['key']}": (effective_text(loc, r), r["bel"])
            for table, rows in load_all(loc).items() for r in rows}


def run(path: str, units: dict[str, tuple[str, str]], pending: bool) -> int:
    records = load(path)
    if not records:
        print(f"рэестра няма або ён пусты: {path}", file=sys.stderr)
        return 0
    errors = validate(records)
    for e in errors:
        print("  памылка:", e, file=sys.stderr)
    if errors:
        return 1
    result = review(records, units, pending)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    stale = sum(1 for r in result if r["stale_quotes"])
    print(f"запісаў {len(records)}, паказана {len(result)}, састарэлых {stale}", file=sys.stderr)
    return 1 if stale else 0
