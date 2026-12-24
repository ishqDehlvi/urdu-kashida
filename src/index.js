import { LONGEST, countLetters, isMinor, pick, rank, spots, stretch } from "./rules.js";

const RUN = "kashida-run";
const WORD = "kashida-word";
const SKIP = "[data-kashida=off], [contenteditable], script, style, textarea, input, select, code, pre, svg, math";
const BUDGET = 10; // milliseconds of work per frame
const runs = new WeakMap(); // run element -> { anchor, text }: the page's own text node, and what it said

const active = new Set(); // every running copy, so that none reacts to another's edits

/**
 * Stretches Urdu text in every element that matches the selector, now and later.
 * Returns { refresh, stop }. stop() puts the page back as it was.
 */
export function kashida(selector = "[data-kashida]", options = {}) {
  if (typeof document === "undefined") return { refresh() {}, stop() {} };
  const max = Math.min(LONGEST, Math.max(1, Math.round(options.max ?? 3)));
  const known = new Map(); // element -> the width it was last laid out for
  const queue = new Set();
  let frame = 0;
  let stopped = false;

  const outermost = (el) => {
    for (let up = el.parentElement?.closest(selector); up; up = up.parentElement?.closest(selector)) el = up;
    return el;
  };
  const add = (el) => {
    if (stopped) return;
    queue.add(outermost(el));
    frame ||= requestAnimationFrame(flush);
  };
  const addAll = () => document.querySelectorAll(selector).forEach(add);

  const note = (records) => {
    for (const { type, target, addedNodes } of records) {
      if (type === "characterData") {
        const run = target.nextSibling;
        if (runs.get(run)?.anchor === target) runs.get(run).changed = true;
      }
      const el = target.nodeType === 1 ? target : target.parentElement;
      const host = el?.closest(selector);
      if (host) add(host);
      else if (type === "attributes" && known.has(el)) add(el);
      for (const node of addedNodes) {
        if (node.nodeType !== 1) continue;
        if (node.matches(selector)) add(node);
        node.querySelectorAll(selector).forEach(add);
      }
    }
  };
  const changes = new MutationObserver(note);
  const sizes = new ResizeObserver((entries) => {
    for (const { target } of entries) {
      if (known.has(target) && Math.abs(widthOf(target) - known.get(target)) > 0.5) add(target);
    }
  });

  function flush() {
    frame = 0;
    for (const copy of active) copy.note(copy.changes.takeRecords());
    const started = performance.now();
    for (const el of queue) {
      if (performance.now() - started > BUDGET) break; // the rest waits for the next frame
      queue.delete(el);
      if (!el.isConnected || !el.matches(selector)) {
        restore(el);
        known.delete(el);
        sizes.unobserve(el);
        continue;
      }
      layOut(el, max);
      if (!known.has(el)) sizes.observe(el);
      known.set(el, widthOf(el));
      loadFont(el);
    }
    for (const el of known.keys()) if (!el.isConnected) known.delete(el), sizes.unobserve(el);
    for (const copy of active) copy.changes.takeRecords(); // our own edits
    cancelAnimationFrame(frame);
    frame = queue.size ? requestAnimationFrame(flush) : 0;
  }

  const wanted = new Set();
  function loadFont(el) {
    const font = fontOf(el);
    if (wanted.has(font)) return;
    wanted.add(font);
    document.fonts.load(font, "محبت").then((faces) => faces.length && (widths.clear(), addAll()), () => {});
  }

  changes.observe(document.documentElement, {
    subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["data-kashida"],
  });
  const self = { note, changes };
  active.add(self);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", addAll, { once: true });
  addAll();

  return {
    refresh: () => (widths.clear(), addAll()),
    stop() {
      for (const copy of active) copy.note(copy.changes.takeRecords());
      stopped = true;
      active.delete(self);
      queue.clear();
      cancelAnimationFrame(frame);
      changes.disconnect();
      sizes.disconnect();
      for (const el of known.keys()) restore(el);
      known.clear();
      for (const copy of active) copy.changes.takeRecords();
    },
  };
}

const widthOf = (el) => el.getBoundingClientRect().width;

/** Undoes our edits inside an element. Text that the page changed meanwhile wins over what we remember. */
function restore(root) {
  for (const run of root.querySelectorAll(RUN)) {
    const kept = runs.get(run);
    if (!kept) run.replaceWith(run.textContent); // copied markup: we do not know its origin
    else {
      if (!kept.changed) kept.anchor.data = kept.text;
      run.remove();
    }
  }
}

function layOut(el, max) {
  restore(el);
  const words = readWords(el);
  if (!words.length || !usesOurFont(words[0].font)) return;

  const lines = readLines(words);
  const match = el.dataset.kashida === "match";
  const widest = Math.max(...lines.map(lineWidth));
  const chosen = lines.map((line) => {
    const free = line.flatMap((word, index) =>
      spots(word.text).map((s) => ({ ...s, word, index, letters: countLetters(word.text), minor: isMinor(word.text) }))
        .filter((c) => grow(c, 1) > 0.02));
    // Small words such as اس and بس are used only when the line has nothing better.
    const better = free.filter((c) => !c.minor);
    const ranked = rank(better.length ? better : free, line.length);
    if (!match) return pick(ranked, 1).map((c) => ({ ...c, length: max }));
    return fill(pick(ranked, 2), widest - lineWidth(line));
  });
  if (!chosen.some((c) => c.length)) return;

  // Put the stretches in, and shorten them wherever they would push a word onto another line.
  const before = lines.flatMap((line, i) => line.map(() => i));
  const wide = overflow(el);
  for (;;) {
    write(words, chosen.flat());
    const after = readLines(words).flatMap((line, i) => line.map(() => i));
    let bad = before.findIndex((line, i) => line !== after[i]);
    bad = bad < 0 ? (overflow(el) > wide + 1 ? 0 : -1) : before[bad];
    if (bad < 0) return;
    restore(el);
    words.forEach((w) => (w.at = w.home));
    // The word that moved may be the first of the next line, so look back to the nearest stretched line.
    let line = Math.min(bad, chosen.length - 1);
    while (line > 0 && !chosen[line].length) line--;
    if (!chosen[line].length) line = chosen.findIndex((c) => c.length);
    if (line < 0) return;
    chosen[line] = chosen[line].map((c) => ({ ...c, length: c.length - 1 })).filter((c) => c.length > 0);
    if (!chosen.some((c) => c.length)) return;
  }
}

/** Chooses lengths that bring a line closest to the wanted extra width without passing it. */
function fill(candidates, room) {
  let best = [];
  let most = 0;
  const [a, b] = candidates;
  for (let i = 0; a && i <= LONGEST; i++) {
    for (let j = 0; j <= (b ? LONGEST : 0); j++) {
      const sum = (i ? grow(a, i) * a.word.size : 0) + (j ? grow(b, j) * b.word.size : 0);
      if (sum > room + 0.5 || sum <= most + 0.5) continue;
      most = sum;
      best = [i && { ...a, length: i }, j && { ...b, length: j }].filter(Boolean);
    }
  }
  return best;
}

const grow = ({ word, at }, length) => measure(word.font, stretch(word.text, at, length)) - measure(word.font, word.text);

/** Every whole word in an element, with the text node it lives in. */
function readWords(el) {
  const words = [];
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, (node) =>
    node !== el && node.nodeType === 1 && node.matches(SKIP) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT);
  if (el.matches(SKIP) || el.isContentEditable) return words;
  let open = null; // the last word, while nothing has separated it from what follows
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (node.nodeType === 1) {
      if (node.tagName === "BR" || !getComputedStyle(node).display.startsWith("inline")) open = null;
      continue;
    }
    const style = getComputedStyle(node.parentElement);
    const font = `${style.fontStyle} ${style.fontWeight} 100px ${style.fontFamily}`;
    // Gradient text is already transparent, so the drawn word could not take its colour.
    const plain = style.webkitTextFillColor !== "rgba(0, 0, 0, 0)" && style.visibility === "visible";
    for (const { 0: text, index } of node.data.matchAll(/\S+/g)) {
      const home = { node, start: index, end: index + text.length };
      const word = { text: plain ? text : "", font, size: parseFloat(style.fontSize), home, at: home };
      if (open && index === 0) open.text = word.text = ""; // one word split over two elements: leave both alone
      words.push(word);
      open = word;
    }
    if (/\s$/.test(node.data)) open = null;
  }
  return words;
}

function rectOf({ at }) {
  const range = document.createRange();
  range.setStart(at.node, at.start);
  range.setEnd(at.node, at.end);
  return range.getBoundingClientRect();
}

function readLines(words) {
  const lines = [];
  let last;
  for (const word of words) {
    const rect = (word.rect = rectOf(word));
    if (!rect.width && !rect.height) {
      lines.length ? lines[lines.length - 1].push(word) : lines.push([word]);
      continue;
    }
    const middle = rect.top + rect.height / 2;
    if (last === undefined || Math.abs(middle - last) > word.size * 0.6) lines.push([]);
    lines[lines.length - 1].push(word);
    last = middle;
  }
  return lines;
}

function lineWidth(line) {
  const seen = line.map((w) => w.rect).filter((r) => r.width);
  return seen.length ? Math.max(...seen.map((r) => r.right)) - Math.min(...seen.map((r) => r.left)) : 0;
}

const overflow = (el) => el.scrollWidth - el.clientWidth;

/**
 * Replaces the text of each affected node with a run of text and stretched words. The page's own text node
 * stays where it was, emptied, so that frameworks holding on to it can still update or remove it.
 */
function write(words, chosen) {
  const byNode = new Map();
  for (const c of chosen) byNode.set(c.word.home.node, [...(byNode.get(c.word.home.node) ?? []), c]);
  for (const [node, list] of byNode) {
    const text = node.data;
    const run = document.createElement(RUN);
    let from = 0;
    const pieces = [];
    const push = (start, end, parent) => {
      if (start === end) return;
      const piece = document.createTextNode(text.slice(start, end));
      parent.append(piece);
      pieces.push({ node: piece, start, end });
    };
    for (const c of list.sort((a, b) => a.word.home.start - b.word.home.start)) {
      const { start, end } = c.word.home;
      push(from, start, run);
      const el = document.createElement(WORD);
      el.dataset.k = stretch(c.word.text, c.at, c.length);
      el.style.setProperty("--kashida", `${grow(c, c.length).toFixed(4)}em`);
      push(start, end, el);
      run.append(el);
      from = end;
    }
    push(from, text.length, run);
    for (const word of words) {
      if (word.home.node !== node) continue;
      const piece = pieces.find((p) => p.start <= word.home.start && word.home.end <= p.end);
      word.at = { node: piece.node, start: word.home.start - piece.start, end: word.home.end - piece.start };
    }
    runs.set(run, { anchor: node, text });
    node.after(run);
    node.data = "";
  }
}

const widths = new Map();
let canvas;

/** Width of a text in em. */
function measure(font, text) {
  const key = `${font}\n${text}`;
  if (!widths.has(key)) {
    canvas ??= document.createElement("canvas").getContext("2d");
    canvas.font = font;
    canvas.direction = "rtl";
    widths.set(key, canvas.measureText(text).width / 100);
  }
  return widths.get(key);
}

const fontOf = (el) => {
  const { fontStyle, fontWeight, fontFamily } = getComputedStyle(el);
  return `${fontStyle} ${fontWeight} 100px ${fontFamily}`;
};

/** Our font adds exactly 0.15em per tatweel to a final ت and stops at five. No other font does. */
function usesOurFont(font) {
  const width = (n) => measure(font, stretch("محبت", 3, n));
  const plain = width(0);
  return Math.abs(width(1) - plain - 0.15) < 0.02 && Math.abs(width(5) - plain - 0.75) < 0.02 && Math.abs(width(7) - width(5)) < 0.02;
}

export { spots, stretch } from "./rules.js";
