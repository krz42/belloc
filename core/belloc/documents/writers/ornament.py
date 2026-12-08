"""Вектарныя кампазіцыі для вокладкі: выява з графічных прымітываў (кругі, лініі, кропкі).

Для кніг, у якіх няма сваёй выявы і партрэта аўтара: лепш простая геаметрыя, чым
пустое поле (docs/new-book.md, «Вокладка і шрыфты»). Без выяў, згенераваных ШІ:
кожная кампазіцыя — дэтэрмінаваны набор фігур Typst, колеры — з прэсэта вокладкі.

    "cover": {"ornament": "horizon"}     # rings | horizon | dots | waves

Кампазіцыя — квадрат SIDE у цэнтры месца для выявы; main — асноўны колер (акцэнт),
second — другі (колер тэксту), абодва #rrggbb.
"""
from __future__ import annotations

import math

SIDE = 70.0      # мм


def _c(color: str, alpha: int = 0) -> str:
    c = f'rgb("{color}")'
    return f"{c}.transparentize({alpha}%)" if alpha else c


def _mm(v: float) -> str:
    return f"{v:.2f}mm"


def _circle(cx, cy, r, stroke="none", fill="none") -> str:
    return (f"#place(top + left, dx: {_mm(cx - r)}, dy: {_mm(cy - r)}, "
            f"circle(radius: {_mm(r)}, stroke: {stroke}, fill: {fill}))")


def _line(x1, y1, x2, y2, stroke) -> str:
    return (f"#place(top + left, line(start: ({_mm(x1)}, {_mm(y1)}), "
            f"end: ({_mm(x2)}, {_mm(y2)}), stroke: {stroke}))")


def rings(main: str, second: str) -> list[str]:
    """Канцэнтрычныя кругі: па чарзе акцэнт і тонкі колер тэксту."""
    c = SIDE / 2
    out = []
    for k in range(1, 9):
        stroke = f"0.9pt + {_c(main)}" if k % 2 else f"0.4pt + {_c(second, 45)}"
        out.append(_circle(c, c, k * SIDE / 17, stroke=stroke))
    out.append(_circle(c, c, SIDE / 34, fill=_c(main)))
    return out


def horizon(main: str, second: str) -> list[str]:
    """Сонца над раўнінай: круг акцэнту і лініі, што шырэюць да нізу."""
    c = SIDE / 2
    out = [_circle(c, SIDE * 0.38, SIDE * 0.15, fill=_c(main, 10))]
    n = 9
    for i in range(n):
        y = SIDE * 0.54 + i * SIDE * 0.055
        half = SIDE / 2 * (0.30 + 0.70 * i / (n - 1))
        out.append(_line(c - half, y, c + half, y, f"{0.4 + 0.08 * i:.2f}pt + {_c(second, 20)}"))
    return out


def dots(main: str, second: str) -> list[str]:
    """Растр кропак: буйныя ў цэнтры, драбнеюць да краёў."""
    n = 11
    step = SIDE / n
    c = SIDE / 2
    far = math.hypot(c - step / 2, c - step / 2)
    out = []
    for i in range(n):
        for j in range(n):
            x, y = step / 2 + i * step, step / 2 + j * step
            k = 1 - math.hypot(x - c, y - c) / far
            r = step * 0.46 * max(k, 0.08)
            out.append(_circle(x, y, r, fill=_c(main if k > 0.35 else second, 0 if k > 0.35 else 40)))
    return out


def waves(main: str, second: str) -> list[str]:
    """Хвалі: сінусоіды адна пад адной, па чарзе акцэнт і колер тэксту."""
    out = []
    rows, seg = 9, 56
    amp, period = SIDE * 0.03, SIDE / 3.5
    for r in range(rows):
        y0 = SIDE * 0.1 + r * SIDE * 0.1
        stroke = f"0.9pt + {_c(main)}" if r % 2 == 0 else f"0.5pt + {_c(second, 35)}"
        phase = r * 0.6
        pts = [(SIDE * t / seg, y0 + amp * math.sin(2 * math.pi * SIDE * t / seg / period + phase))
               for t in range(seg + 1)]
        out += [_line(x1, y1, x2, y2, stroke) for (x1, y1), (x2, y2) in zip(pts, pts[1:])]
    return out


ORNAMENTS = {"rings": rings, "horizon": horizon, "dots": dots, "waves": waves}


def markup(name: str, main: str, second: str) -> str:
    """Выраз Typst (без «#»): квадрат з кампазіцыяй па цэнтры месца для выявы."""
    shapes = "\n".join(ORNAMENTS[name](main, second))
    return f"align(center + horizon, box(width: {_mm(SIDE)}, height: {_mm(SIDE)})[\n{shapes}\n])"
