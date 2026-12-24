// Which letters may stretch, and which word in a line should. No page access here, so it runs anywhere.
// The rules come from Persian Nastaliq sources; see RESEARCH.md.

export const TATWEEL = "\u0640";
export const LONGEST = 5;

const MARK = /[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]/;
const LETTER = /[\u0620-\u063f\u0641-\u064a\u0671-\u06d3\u06d5]/;
const BEH = "بپتٹث";
const KAF = "کگ";
const SEEN = "سش";
const AFTER_SEEN = BEH + "نیئ" + SEEN; // the letters the font's long س can join to

/** Places in a word where tatweels may go: [{ at, kind }]. `at` is the index to insert them at. */
export function spots(word) {
  if (word.includes(TATWEEL)) return [];
  const letters = [];
  for (let i = 0; i < word.length; i++) {
    if (LETTER.test(word[i])) letters.push({ char: word[i], start: i, end: i + 1 });
    else if (MARK.test(word[i]) && letters.length) letters[letters.length - 1].end = i + 1;
  }
  const last = letters.length - 1;
  if (last < 1) return [];

  const found = [];
  letters.forEach(({ char, start, end }, i) => {
    const next = letters[i + 1];
    if (i === last) {
      // After a س the font gives the tatweels to the س, so a final ت cannot stretch there.
      const seenBefore = SEEN.includes(letters[i - 1].char) && letters[i - 1].end === start;
      if (KAF.includes(char) || (BEH.includes(char) && !seenBefore)) found.push({ at: start, kind: "final" });
      else if (SEEN.includes(char)) found.push({ at: start, kind: "seen-final" });
    } else if (SEEN.includes(char) && next.start === end && AFTER_SEEN.includes(next.char)) {
      if (!(next.char === "ی" && i + 1 === last)) found.push({ at: end, kind: "seen" });
    }
  });
  return found;
}

// Small connecting words. Stretching them draws the eye to nothing.
const MINOR = new Set("اس کس جس ان ایک یک اک تک اب جب تب کب سب بس پس بہت لیک جبکہ".split(" "));

export function isMinor(word) {
  return MINOR.has([...word].filter((c) => LETTER.test(c)).join(""));
}

export function stretch(word, at, length) {
  return word.slice(0, at) + TATWEEL.repeat(length) + word.slice(at);
}

const LIKING = { seen: 3, final: 2.5, "seen-final": 2 };

/**
 * Orders the candidates of one line, best first. Each is { index, at, kind, letters }, where index is the
 * word's place in a line of `count` words. The middle of the line is best and its ends are worst.
 */
export function rank(candidates, count) {
  const middle = (count - 1) / 2;
  const score = ({ index, kind, letters }) => {
    const off = middle ? Math.abs(index - middle) / middle : 0;
    const edge = count > 3 && (index === 0 || index === count - 1) ? 1.5 : 0;
    return LIKING[kind] - off - edge - (letters < 3 ? 0.75 : 0);
  };
  return candidates
    .map((c) => [score(c), c])
    .sort(([a, x], [b, y]) => b - a || x.index - y.index || x.at - y.at)
    .map(([, c]) => c);
}

/** Takes up to `limit` candidates, never two in the same word or in neighbouring words. */
export function pick(ranked, limit) {
  const chosen = [];
  for (const c of ranked) {
    if (chosen.length === limit) break;
    if (chosen.every((o) => Math.abs(o.index - c.index) > 1)) chosen.push(c);
  }
  return chosen;
}

export function countLetters(word) {
  return [...word].filter((c) => LETTER.test(c)).length;
}
