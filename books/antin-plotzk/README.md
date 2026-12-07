# З Полацка ў Бостан — беларускі пераклад

Пераклад успамінаў **Мэры Энцін** (Mary Antin, 1881–1949) «From Plotzk to Boston» пра тое, як вясной
1894 года яе маці з чатырма дзецьмі ехала з Полацка праз Вільню, Германію і гамбургскі каранцін да
бацькі ў Бостан. Першае выданне — W. B. Clarke & Co., Boston, 1899, з прадмовай Ізраэля Зангвіла
(1864–1926). «Plotzk» у назве — памылка друку: гаворка пра Полацк.
Агульныя правілы — [AGENTS.md](../../AGENTS.md) і [docs/new-book.md](../../docs/new-book.md); стыль —
[STYLE.md](STYLE.md); імёны і тэрміны — [glossary.json](glossary.json); заданне агентам —
[AGENT_BRIEF.md](AGENT_BRIEF.md).

> Нейрапераклад: тэкст перакладзены моўнай мадэллю, чалавекам цалкам не вычытаны.
> Нейрапераклад: мадэль Claude Opus 5.5 (Anthropic).

## Правы

Кніга выйшла ў ЗША ў 1899 годзе; аўтарка памерла ў 1949-м, аўтар прадмовы — у 1926-м: арыгінал у
грамадскім набытку. Пераклад — CC BY-SA 4.0 ([../../games/LICENSE.md](../../games/LICENSE.md)).

## Арыгінал

Скан Google Books з бібліятэкі Радкліф-каледжа на archive.org:
<https://archive.org/details/fromplotzktobos00antigoog>. Захоўваецца толькі ў `local/`.

| | |
|---|---|
| файл | `local/books/antin-plotzk/original/fromplotzktobos00antigoog.pdf` |
| SHA-256 | `9da672de9e4abcc57e0e2b675a68e3206cc163e06121d6352bb44ce739f81b6a` |
| часткі | `ch01` — прысвячэнне і прадмова Зангвіла, `ch02` — уступ аўтаркі, `ch03`–`ch06` — падарожжа: Вільня і мяжа, Германія, Гамбург, мора і Бостан (часткі — для працы, у кнізе загалоўкаў не маюць) |

## Праца з перакладам

У скане няма тэкставага пласта: `extract` распазнае старонкі праз Tesseract (`"ocr": "eng"`; патрэбныя
`tesseract-ocr-eng` і `jbig2dec`), потым тэкст вычытваецца скрыптам
[research/fix_source.py](research/fix_source.py): ён зверае абзацы і словы з транскрыпцыяй таго ж
выдання на Project Gutenberg (#20638) і пакідае старонку PDF у пазнацы блока.

```bash
python -X utf8 -m belloc book extract antin-plotzk
curl -L -o pg20638.txt https://www.gutenberg.org/cache/epub/20638/pg20638.txt
python -X utf8 books/antin-plotzk/research/fix_source.py local/books/antin-plotzk/source/_all.md pg20638.txt
python -X utf8 -m belloc book split antin-plotzk
python -X utf8 -m belloc book check antin-plotzk
python -X utf8 -m belloc book build antin-plotzk      # MD, EPUB, PDF у local/books/…/build/
```

Сабраць кнігу без арыгінала (праверка пар прапускаецца): `book build --draft antin-plotzk`.

## Як перакладалася

12 пачак па ~1 500 слоў, пяць хваляў праз `belloc book batch` ([batches.json](batches.json)): спачатку
пробная пачка `ch03-a` (рашэнні — у STYLE.md), потым не больш за тры агенты адначасова; паміж хвалямі —
`batch lint`, вычытка, `apply`, `book check`, `book lint`, гласарый.

## Адкрытае

- «Hospitalnayah Ulitza» (Вільня, ch03) — «Шпітальная вуліца» па сэнсе; цяперашняя назва не пацверджана.
