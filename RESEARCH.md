# Automatic kashida for Urdu on the web: research

24 December 2026. The first half is the research done before any code; the results follow it.

## Finding

Inserting the kashida character (tatweel, U+0640) is a solved problem for Naskh-style fonts and
gives no good result in any Nastaliq font tested: nothing happens, or a flat bar is added. A package
that only inserts it would not be good enough for Nastaliq sites. The gap is good kashida in Nastaliq.

## Font test

Chrome 156, 32px, fonts confirmed loaded. Width in px of each word, plain -> with five tatweels.

| Font | نقش | محبت | کتاب | Result |
| --- | --- | --- | --- | --- |
| Noto Nastaliq Urdu | 53 -> 53 | 66 -> 66 | 64 -> 64 | Nothing happens; the glyph has zero width |
| Mehr Nastaliq (npm `mehr` 2.0.1) | 40 -> 40 | 45 -> 45 | 49 -> 49 | Nothing in these words; its readme claims "limited" support |
| Gulzar | 47 -> 83 | 54 -> 89 | 53 -> 89 | Stretches, but as a flat bar that breaks the slope |
| Noto Naskh Arabic | 54 -> 87 | 71 -> 105 | 58 -> 91 | Works |
| Amiri | 53 -> 82 | 55 -> 85 | 55 -> 96 | Works |
| Vazirmatn | 65 -> 109 | 80 -> 124 | 63 -> 106 | Works |

HarfBuzz confirms the zero advance in the macOS copy of Noto Nastaliq. Apple's DecoType Nastaleeq
does give it width, but its look was not checked, and it is an Apple system font.
Not tested: Jameel Noori Nastaleeq, Safari, Firefox.

## The supplied test (`kashida-tests.pdf` and `.typ`)

A Typst document that inserts 0, 5, 19 and 40 tatweels into السلام علیکم ورحمۃ اللہ in nine fonts, through a
`kashida.wasm` plugin. The plugin was not supplied, so its source and rules are unknown and the test was not rerun.

| Font | Result in the PDF |
| --- | --- |
| Noto Nastaliq Urdu | No change at any count; matches the browser test |
| Awami Nastaliq | Letters do not join even at count 0, so this says nothing about its kashida |
| Nafees Nastaleeq | Stretches and stays joined, but as a flat bar with visible segments; the kaf changes shape |
| Nafees Web Naskh, PakType (5 fonts) | Stretch |

- The plugin stretches after the kaf in علیکم. Raqim's Nastaliq rules forbid that, so the same positions
  should not be reused for Nastaliq.
- Counts of 19 and 40 are far too long for normal text. A length limit is needed.
- Nafees Nastaleeq is a possible fallback. Its licence reportedly requires renaming modified copies and forbids selling the
  font alone. Read the original licence before bundling it.

## Browser support

- `text-justify: kashida` is not supported in Chrome 156 (tested).
- A Chromium "intent to prototype" was posted on 5 August 2026. It does not mention Nastaliq.
  https://groups.google.com/a/chromium.org/g/blink-dev/c/WtV5cKOvhhc
- W3C gap analysis: https://www.w3.org/TR/alreq-gap/

## Existing npm packages

| Package | Covers | Downloads, 23 Nov - 22 Dec 2026 |
| --- | --- | --- |
| `kashida-justify` | Arabic paragraphs, Naskh rules | 1,879 |
| `ar-justify` | Prose and poetry; has `style: "nastaliq"` rules | 1,181 |
| `@nagwa-limited/kashida-engine` | Equal-width poem lines | 296 |
| `bekesh` | One Persian/Arabic line, Naskh fonts | 89 |

`kashida` is taken by an unrelated checker. `urdu-kashida`, `kashida-web`, `react-kashida` and
`nastaliq-kashida` returned "not found" on 24 December 2026.

`ar-justify` picks Nastaliq positions, but its stretching still depends on the font, so it should not help with
Noto Nastaliq. This is inferred from its documentation and the font test; the package was not run.

## The paper

Sui and Lessani, "Design Principles of Kashida Justification", Cartographic Perspectives 107,
DOI 10.14714/CP107.2055.

- About Arabic and Persian map labels. Useful principles: only inside words, only after letters that
  join forward, avoid very short words, do not overuse.
- Calls kashida rather uncommon in Nastaliq. Gives no algorithm, numeric limits or code.
- Licence CC BY-NC-ND 4.0: cite it, do not copy its text or figures into the package.

## Placement rules

Raqim Kashida (MIT) has a small Nastaliq rule set: https://github.com/aliftype/raqim-kashida

- Prefer seen/sheen.
- Never after kaf or lam, nor after an initial beh-type letter: it reads as a seen.
- Never before ain, feh, qaf, tah, hah, sad, waw or a final yeh.

These come from a manual on the Farsi hand. An Urdu reader should check them, including ٹ ڈ ڑ ے ھ.

The `kashida-rs` readme (its author's account name matches the Chromium proposal's) also says calligraphic Nastaliq
faces should not be elongated by plain insertion: https://github.com/hjanuschka/kashida-rs

## Approaches

1. **Insert tatweel only.** Small and quick, but already exists, and looks poor or does nothing in Nastaliq.
2. **Draw the text as SVG.** Looks right when prepared by hand for chosen shers. Doing it live needs a shaping engine and the font file, and the drawing
   is not selectable text.
3. **A Nastaliq font with real stretched letters, plus a small script. Recommended.** Extend Noto
   Nastaliq Urdu (SIL OFL 1.1) so that tatweels select curved, longer letter shapes. The script chooses
   the words and lengths. Text stays real text. The result must stay under the OFL.

## Risks to settle in a prototype

- Whether stretched shapes look right to a Nastaliq reader. This is the main risk.
- Tatweels must stay out of copied text, search and screen readers.
- Font file size, and the same result in Safari and Firefox.
- It works only with the supplied font. With other Nastaliq fonts the script should leave text alone.

## Proposed first version

- For headings, single lines and shers, not body paragraphs.
- Install, import once, then add a class or attribute. Automatic for new content, and removable.
- Naskh fonts use ordinary tatweel.

## Can it be done for Nastaliq? Second round of research

Yes for the letter shapes tested; the full chain (font + browser + script) is not proven yet.

**Shape test:** `stretch-test.svg` shows محبت and کتاب, plain on the right, then stretched by 300 and 600 units
(about 2 and 4 dots). The final ت and ب are the real Noto Nastaliq outlines, widened smoothly with their vertical
thickness unchanged. Joins look the same as in the plain words. It is a drawing, not a font.

**Earlier work**

- Shahab Mohsen, "The Problem of Stretching in Persian Calligraphy and a New Type 3 PostScript Nastaliq Font",
  University of Waterloo, 2010: https://hdl.handle.net/10012/4974 . Stretching live did not work for every letter, because a
  person had to choose the part to stretch. He made fixed stretched versions instead: over 1,200 glyphs in all.
- "Supporting automatic word stretches for Nastaliq font in LaTeX" (slides):
  https://cs.uwaterloo.ca/~dberry/ATEP/Slides/KimiyaMohammadtaheri.pdf . A short automatic algorithm and letter lists.
- Noto Nastaliq issue 18, a request for a kashida version, was closed in 2022 with the suggestion that the community do it:
  https://github.com/notofonts/nastaliq/issues/18
- John Hudson recommends turning runs of tatweels into ready-made shapes for styles like Nastaliq:
  https://typedrawers.com/discussion/5704
- Jameel Noori Kasheeda is an existing Urdu font of this kind. No clear licence was found, so do not reuse it.

**Rules to start from (Persian Nastaliq; an Urdu calligrapher should confirm)**

- Two kinds of stretch: the letter itself (last or standalone) or one join. At most one join per word.
- Last letters that stretch: ب پ ت ث ک گ. By shape, ٹ should follow ت (our assumption).
- First letters: ج چ ح خ ف ق. Not ب پ ت ث ی ک گ.
- ک گ do not stretch at the start or middle of a word.
- ف ق ع غ in the middle: only before ر ز ژ.
- Not before و or ا, nor before a last ن or ق.
- س ش stretch, but not before ج-type letters, م, ہ or ی.
- Length: one to five dots. Preferably one full stretch or two half stretches per line; up to three is acceptable.
- Not in neighbouring words. Avoid the start and end of a line; the middle is best.

The sources disagree in places. The slides' list omits س as a first letter while the thesis allows it with conditions.
The thesis's rule 9 examples are images, so its exact letter forms still need reading by eye.
By these rules محبت and کتاب are good cases. نقش is not: ق is followed by ش, not ر.

## Build order

1. Font prototype: stretched final ب پ ت ٹ ث in several lengths, selected by typing tatweels.
2. Test in Chrome, Safari and Firefox, including copy and search.
3. Then ک گ and س ش (done, see below), then the joins, which need new drawing rather than widening.
4. The script (rules above), then the npm package.

## Test font: result (24 Dec 2026)

Step 1 works. `font/build.py` builds `font/dist/UrduKashidaNastaliq-Regular` (ttf and woff2) from Noto Nastaliq Urdu 3.009, regular weight only.

- One to five tatweels before a final ب پ ت ٹ ث pick one of five lengths, each 150 units (about one dot) longer. More than five give the longest.
- The dots move with the stretch. Letters after ا د ر و take the standalone shape.
- One source rule had to go: it merged pairs of tatweels, which halved the count.
- Checked with HarfBuzz (`font/check.py`) on the Ghalib, Mir, Iqbal and Akbar divans: normal text shapes the same as in Noto, and every word ending in these letters stretches at 1 to 7 tatweels with the rest of the word unchanged.
- Chrome: all lengths work. The tatweels can come from CSS (`::before` with `content: attr(data-k)`), so the page text stays plain: selected text has no tatweels and the browser's find locates the word.
- WebKit (macOS Quick Look): shapes correctly, both from CSS and typed. Safari itself, iPhone and Firefox are not tested. Nor are screen readers, which may read CSS content.
- Before release: "Noto" is not in the font's name, the licence must stay OFL, and a calligrapher should check the shapes.

### ک and گ added

- Final and standalone ک گ stretch at the same five lengths. Only the bowl stretches; the stem, the arm and the second stroke of گ move across unchanged. At the start or middle of a word they never stretch.
- The stretch is spread over x = 80 to 830. A narrower spread (200 to 800) made the turn into the stem look square at the longest length.
- The same HarfBuzz checks pass on the four poets, now for words ending in ب پ ت ٹ ث ک گ. Chrome and macOS Quick Look (WebKit) both draw them correctly.

### س and ش added

- Stretched, they lose their teeth (Mohsen thesis, "Shape Changes"). Noto already draws this toothless form but only uses it when two seens meet, as in سست. The font now also uses it when tatweels are typed, and lengthens it.
- **Where the tatweels go:** after a س ش at the start or middle of a word (دوسـت), before it at the end (آتـش). For every other letter they still go before the final letter.
- So in دوست a tatweel between س and ت stretches the س. The ت cannot be stretched in such words.
- Start or middle: only before ب-type letters (ب پ ت ٹ ث ن ی as teeth), before a final ن, or before another س ش. The font leaves it alone before ج-type letters, م, ہ, final ی (thesis rule 10) and also before ا د ر و ک گ ل ع ف ق ط, where Noto has no toothless form.
- End or standalone: Noto has no such shape, so the toothless stroke is joined to the original bowl. This one is our construction and most needs a calligrapher's eye.
- The letter before changes to its low-tail form, as Noto does for two seens.
- `font/check.py` passes on the four poets: normal text unchanged, 970 of 2,638 places with س ش stretch, no failures. Chrome and Quick Look (WebKit) draw them correctly.

## The script and package (24 Dec 2026)

- **No hairline in WebKit.** The real word stays in the page but invisible, and the whole stretched word is drawn over it by one `::before`. The pseudo-element has empty alternative text for screen readers (not tested with one).
- **Frameworks.** The page's own text node stays in place, emptied, with our copy beside it. If the framework changes or removes its node, our copy follows. `stop()` restores everything. Tested by imitating those edits, not with React itself.
- **Choice of word.** Prefers the middle of the line, then س ش inside a word, then final letters. Avoids small connecting words: over all Ghalib's shers the first version kept choosing اس, ایک and کس.
- **Length.** Three by default, shortened until no line break moves.
- **`match`** for shers: over the 1,598 Ghalib shers the average gap between the two lines at 32px fell from 55px to 41px (measured before small words were skipped). None got worse. Many shers have no word that can stretch in the shorter line.
- **Speed.** 600 lines take 0.3 s in Chrome and 1.1 s in WebKit, spread over frames so the page does not freeze.
- `test/browser.html` has 31 checks. All pass in Chrome and in WebKit (WKWebView on this Mac).
- **Left out:** Naskh fonts. Only the supplied font is stretched.

### Changes after the first look (24 Dec 2026)

- The stretched stroke of a joined س ش was too flat and even, and had a square knob where it met the bowl. It is now drawn as two smooth curves: it slopes, is widest in the middle, and meets the bowl cleanly. ش's dots sit over the stroke.
- A steeper slope than now (0.08 per unit) lets the tail of the letter before show above the stroke.
- Small words (اس, بس) are now used when a line has nothing better, so بس کہ دشوار ہے ہر کام کا آساں ہونا gets one.
