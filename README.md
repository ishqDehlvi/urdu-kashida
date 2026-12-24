# urdu-kashida

Automatic kashida (کشیدہ) for Urdu Nastaliq on the web. Mark an element, and the script picks a word in each line and
stretches it with real curved letter shapes, not a flat bar.

The page's text stays plain Urdu: copying, searching and screen readers see `محبت`, never `محبـــت`.

> Test version. The shapes still need checking by an Urdu calligrapher.

## Use

Not on npm yet. Install it from GitHub:

```bash
npm install github:ishqDehlvi/urdu-kashida
```

```js
import "urdu-kashida/style.css";
import "urdu-kashida/auto";
```

```html
<h1 data-kashida>دوست کی محبت</h1>
```

That is all. Text added or changed later is handled too.

| Attribute | What it does |
| --- | --- |
| `data-kashida` | At most one stretched word per line. Never changes where lines break. |
| `data-kashida="match"` | For a sher: stretches up to two words in the shorter line, to bring the lines closer in length. |
| `data-kashida="off"` | Leaves this part alone. |

The attribute also sets the font, a line height and right-to-left direction. Any CSS rule of yours overrides them.

### From your own code

```js
import { kashida } from "urdu-kashida";

const live = kashida(".poem", { max: 4 }); // any selector; longest stretch 1 to 5, default 3
live.refresh(); // after a change the script cannot see, such as a new font size
live.stop(); // puts the page back
```

With your own selector, set `font-family: "Urdu Kashida Nastaliq"` on those elements.

In React and similar, call `kashida()` in an effect, after the page has loaded, and `stop()` when it unmounts.

## Which letters

- Final ب پ ت ٹ ث ک گ س ش.
- س ش at the start or middle of a word, before ب-type letters, ن, or another س ش.
- Small words such as اس, ایک and بس are used only when a line has nothing better. Some lines have no letter that may
  stretch, and stay as they are.

## Limits

- Works only with the font in this package. Text in any other font is left alone.
- Regular weight only.
- Meant for headings, single lines and verses, not long paragraphs.
- Gradient text and a word split over two elements are left alone.

## Develop

```bash
python3 -m venv .venv && .venv/bin/pip install fonttools brotli
.venv/bin/python font/build.py        # builds the font
python3 font/check.py some-text.json  # compares it with Noto; needs HarfBuzz
npm test                              # the word-choosing rules
python3 -m http.server                # then open /demo.html and /test/browser.html
```

`RESEARCH.md` has the sources and decisions.

## Licence

Code: MIT. Font: SIL Open Font License 1.1, based on Noto Nastaliq Urdu.
