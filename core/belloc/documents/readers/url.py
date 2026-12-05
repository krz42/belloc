"""Старонка ў сеціве → блокі: толькі галоўны тэкст (trafilatura), без меню,
рэкламы і каментароў. Выявы застаюцца спасылкамі на сеціва.
"""
from __future__ import annotations

from belloc.documents.readers import Source
from belloc.documents.readers.html import parse_html


def read(path: str, **_) -> Source:
    import trafilatura

    page = trafilatura.fetch_url(path)
    if not page:
        raise ValueError(f"не атрымалася спампаваць {path}")
    html = trafilatura.extract(page, url=path, output_format="html", include_images=True,
                               include_formatting=True, include_tables=True, favor_precision=True)
    if not html:
        raise ValueError(f"на старонцы не знойдзены галоўны тэкст: {path}")
    src = parse_html(html, path)
    meta = trafilatura.extract_metadata(page, default_url=path)
    if meta is not None:
        for key in ("title", "author"):
            if getattr(meta, key, None):
                src.meta[key] = getattr(meta, key)
    src.meta["source"] = path
    return src
