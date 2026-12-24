import assert from "node:assert/strict";
import { test } from "node:test";
import { isMinor, pick, rank, spots, stretch } from "../src/rules.js";

const shown = (word) => spots(word).map((s) => stretch(word, s.at, 1));

test("final letters take the tatweel before them", () => {
  assert.deepEqual(shown("محبت"), ["محبـت"]);
  assert.deepEqual(shown("کتاب"), ["کتاـب"]);
  assert.deepEqual(shown("خاک"), ["خاـک"]);
  assert.deepEqual(shown("آتش"), ["آتـش"]);
});

test("a seen inside a word takes it after, and keeps a following ت from stretching", () => {
  assert.deepEqual(shown("دوست"), ["دوسـت"]);
  assert.deepEqual(shown("حسن"), ["حسـن"]);
  assert.deepEqual(shown("ہستی"), ["ہسـتی"]);
});

test("a seen before ج م ہ ا ر ک or a final ی does not stretch", () => {
  for (const word of ["سجدہ", "رسم", "سہل", "اساس".slice(0, 3), "سر", "شکر", "ایسی"]) assert.deepEqual(shown(word), [], word);
});

test("ک and گ stretch only at the end", () => {
  assert.deepEqual(shown("کر"), []);
  assert.deepEqual(shown("شگفتہ"), []);
  assert.deepEqual(shown("اشک"), ["اشـک"]);
});

test("vowel marks and punctuation stay with their letters", () => {
  assert.deepEqual(shown("شبِ"), ["شـبِ"]);
  assert.deepEqual(shown("مَسْت،"), ["مَسْـت،"]);
  assert.deepEqual(shown("«کتاب»"), ["«کتاـب»"]);
});

test("nothing to do in other text", () => {
  for (const word of ["", "و", "ہم", "hello", "۱۲۳", "محبـت"]) assert.deepEqual(shown(word), [], word);
});

test("the middle of a line is preferred, and neighbours are never both chosen", () => {
  const c = (index) => ({ index, at: 1, kind: "final", letters: 4 });
  const ranked = rank([c(0), c(3), c(4), c(6)], 7);
  assert.equal(ranked[0].index, 3);
  assert.deepEqual(pick(ranked, 1).map((x) => x.index), [3]);
  assert.deepEqual(pick(ranked, 2).map((x) => x.index), [3, 0]);
});

test("small connecting words are recognised, with or without marks", () => {
  assert.ok(["اس", "اُس", "ایک", "جس،"].every(isMinor));
  assert.ok(!["محبت", "شب", "آتش"].some(isMinor));
});
