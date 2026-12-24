"""Builds a test Nastaliq font with letters that stretch when tatweels (U+0640) are typed next to them.

Final ب پ ت ٹ ث ک گ س ش: tatweels before the letter. س ش at the start or middle of a word: tatweels after it,
and only where the font has a toothless form (before ب-type letters and ن).

Source: Noto Nastaliq Urdu (SIL OFL 1.1). One to five tatweels select one of five ready-made lengths;
more than five give the longest. Run: .venv/bin/python font/build.py
"""
import copy
from pathlib import Path
from types import SimpleNamespace

from fontTools.otlLib.builder import ChainContextSubstBuilder, ChainContextualRule, SingleSubstBuilder
from fontTools.pens.basePen import decomposeQuadraticSegment
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables
from fontTools.ttLib.tables.otBase import BaseTable
from fontTools.varLib.instancer import instantiateVariableFont

HERE = Path(__file__).parent
SOURCE = HERE / "source" / "NotoNastaliqUrdu[wght].ttf"
OUT = HERE / "dist"
FAMILY = "Urdu Kashida Nastaliq"

LENGTHS = 5
STEP = 150  # font units added per tatweel (1000 = the font size)
# Each shape with the part of it that stretches, as x from and to in font units; None is worked out from its width.
# Beh is the body shared by ب پ ت ٹ ث (the dots are separate marks). In kaf and gaf only the bowl stretches;
# the stem and arm to its right move across unchanged.
BOWL = (80, 830)
LETTERS = {"BehxFin": None, "BehxFin.soft": None, "BehxSep": None,
           "KafFin": BOWL, "KafFin.HR": BOWL, "KafFin.V": BOWL, "KafSep": BOWL,
           "GafFin": BOWL, "GafFin.HR": BOWL, "GafFin.V": BOWL, "GafSep": BOWL}
TATWEEL = "TatweelNS"
USED = "TatweelNS.used"  # a tatweel already spent on a seen, so the next letter does not count it
MAX_RUN = 10  # longest run of tatweels the rules look at

# Seen loses its teeth when stretched. Noto draws that form but uses it only when two seens meet.
SEEN_INI = "SeenIni.SWoutT2"
SEEN_MED = [f"SeenMed.SWin{x}outT2" for x in ("A", "B", "C", "D", "F", "FF", "G")]
SEEN_FINALS = ("SeenFin", "SeenFin.2")
SEEN_ZONE = (0, 600)
# After a joined letter the right end must stay as it is, because the letter before overlaps it. The rest is drawn anew
# as two curves, the top edge and the underside. Each starts where the original edge lies flat, and hands over to the
# original this much further right.
SEEN_REACH = 170
SEEN_LIFT = 0.08  # how much the stroke rises to the right, per unit of stretch
SEEN_BELLY = 0.05  # how steeply the underside first drops, which makes the stroke widest in the middle
KNOB = -19  # the stroke's left tip bulges past the bowl of a final seen; there, nothing goes further left than this
BOWL_JOIN = (724, 329)  # where the long stroke meets the bowl of a final seen


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)


def stretcher(zone, amount, lift=0.0, offset=(0, 0), ease=None):
    """Moves points sideways, gradually along the flat of the stroke, so its vertical thickness is unchanged."""
    a, b = zone

    def move(x, y):
        u = (ease or smooth)((x - a) / (b - a))
        return x + amount * u + offset[0], y + amount * lift * u + offset[1]

    move.end = (amount + offset[0], amount * lift + offset[1])  # how far everything past the stretch moves
    return move


def split(p0, p1, p2, n):
    """Cuts one quadratic curve into n equal parts."""
    at = lambda t: tuple((1 - t) ** 2 * p0[i] + 2 * (1 - t) * t * p1[i] + t * t * p2[i] for i in (0, 1))
    for k in range(n):
        s, e = k / n, (k + 1) / n
        ctrl = tuple((1 - s) * (1 - e) * p0[i] + (s + e - 2 * s * e) * p1[i] + s * e * p2[i] for i in (0, 1))
        yield ctrl, at(e)


def even(t):
    return max(0.0, min(1.0, t))


def cut_right_end(quads, x_top, x_under):
    """The part of a medial seen that stays: from the top edge, round the right end, to the underside."""
    def crossing(quad, x):
        lo, hi = 0.0, 1.0
        rising = quad[2][0] > quad[0][0]
        at = lambda t: [(1 - t) ** 2 * quad[0][i] + 2 * (1 - t) * t * quad[1][i] + t * t * quad[2][i] for i in (0, 1)]
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if (at(mid)[0] < x) == rising else (lo, mid)
        between = lambda a, b: tuple(a[i] + (b[i] - a[i]) * lo for i in (0, 1))
        return tuple(at(lo)), between(quad[0], quad[1]), between(quad[1], quad[2])

    n = len(quads)
    first = next(k for k, q in enumerate(quads) if q[0][0] < x_top <= q[2][0])
    last = next(k for k, q in enumerate(quads) if q[0][0] >= x_under > q[2][0])
    here, _, after = crossing(quads[first], x_top)
    out = [(here, after, quads[first][2])]
    k = (first + 1) % n
    while k != last:
        out.append(quads[k])
        k = (k + 1) % n
    here, before, _ = crossing(quads[last], x_under)
    return out + [(quads[last][0], before, here)]


def medial_seen(font, name, amount, offset, bowl):
    rec = DecomposingRecordingPen(font.getGlyphSet())
    font.getGlyphSet()[name].draw(rec)
    quads, cur, start = [], None, None
    for op, pts in rec.value:
        if op == "moveTo":
            cur = start = pts[0]
        elif op == "qCurveTo":
            for ctrl, end in decomposeQuadraticSegment(pts):
                quads.append((cur, ctrl, end))
                cur = end
        else:
            end = pts[0] if op == "lineTo" else start
            if end != cur:
                quads.append((cur, tuple((cur[i] + end[i]) / 2 for i in (0, 1)), end))
            cur = end
    pen = TTGlyphPen(None)
    if bowl:
        seen_bowl(font, pen)
    out = Cu2QuPen(pen, 0.5)
    put = lambda p: (max(p[0], KNOB) + offset[0] if bowl else p[0], p[1] + offset[1])
    if amount == 0:
        out.moveTo(put(quads[0][0]))
        for _, c, e in quads:
            out.qCurveTo(put(c), put(e))
        out.closePath()
        return pen.glyph()

    right = lambda p: (p[0] + offset[0] + amount, p[1] + offset[1] + amount * SEEN_LIFT)
    under = 0  # the outline starts at the flat of the underside
    top = next(k for k, (_, c, e) in enumerate(quads) if e[0] > 100 and c[1] == e[1])
    end = cut_right_end(quads, quads[top][2][0] + SEEN_REACH, quads[under][0][0] + SEEN_REACH)
    slope = lambda a, b: (b[1] - a[1]) / (b[0] - a[0])

    out.moveTo(put(quads[under][0]))
    k = under
    while True:  # the left end, unchanged
        out.qCurveTo(put(quads[k][1]), put(quads[k][2]))
        if k == top:
            break
        k = (k + 1) % len(quads)
    a, b = put(quads[top][2]), right(end[0][0])
    reach = (b[0] - a[0]) * 0.4
    out.curveTo((a[0] + reach, a[1]), (b[0] - reach, b[1] - reach * slope(end[0][0], end[0][1])), b)
    for _, c, e in end:
        out.qCurveTo(right(c), right(e))
    a, b = right(end[-1][2]), put(quads[under][0])
    reach = (a[0] - b[0]) * 0.4
    out.curveTo((a[0] - reach, a[1] - reach * slope(end[-1][2], end[-1][1])),
                (b[0] + reach, b[1] - reach * SEEN_BELLY), b)
    out.closePath()
    return pen.glyph()


def seen_bowl(font, pen):
    """The bowl of the final seen, cut off with a straight line where its teeth begin."""
    coords, _, flags = font["glyf"]["SeenFin"].getCoordinates(font["glyf"])
    pts = [tuple(p) for p in coords]
    i, j = pts.index((735, 448)), pts.index((745, 335))
    kept = [(p, bool(f & 1) or k in (i, j)) for k, (p, f) in enumerate(zip(pts, flags)) if not i < k < j]
    first = next(k for k, (_, on) in enumerate(kept) if on)
    kept = kept[first:] + kept[:first]
    pen.moveTo(kept[0][0])
    off = []
    for p, on in kept[1:] + kept[:1]:
        if not on:
            off.append(p)
        else:
            pen.qCurveTo(*off, p) if off else pen.lineTo(p)
            off = []
    pen.closePath()


def stretched_glyph(font, name, move, bowl=False):
    rec = DecomposingRecordingPen(font.getGlyphSet())
    font.getGlyphSet()[name].draw(rec)
    pen = TTGlyphPen(None)
    if bowl:
        seen_bowl(font, pen)
    m = lambda p: tuple(round(v) for v in move(*p))
    cur = None
    for op, pts in rec.value:
        if op == "moveTo":
            pen.moveTo(m(pts[0]))
            cur = pts[0]
        elif op == "lineTo":
            start, end = cur, pts[0]
            for k in range(1, 9):
                pen.lineTo(m(tuple(start[i] + (end[i] - start[i]) * k / 8 for i in (0, 1))))
            cur = end
        elif op == "qCurveTo":
            if pts[-1] is None:
                raise ValueError(f"{name}: contour without on-curve points")
            for ctrl, end in decomposeQuadraticSegment(pts):
                for c, e in split(cur, ctrl, end, 6):
                    pen.qCurveTo(m(c), m(e))
                cur = end
        elif op in ("closePath", "endPath"):
            pen.closePath()
        else:
            raise ValueError(op)
    return pen.glyph()


def add_glyphs(font):
    """Adds the stretched shapes. Returns {new name: (original, move)}."""
    glyf, hmtx = font["glyf"], font["hmtx"]
    gdef = font["GDEF"].table.GlyphClassDef.classDefs
    made = {}

    def add(new, name, move, bowl=False, glyph=None):
        glyf[new] = glyph or stretched_glyph(font, name, move, bowl)
        glyf[new].recalcBounds(glyf)
        width = hmtx[name][0]
        hmtx[new] = (round(width + move.end[0]), glyf[new].xMin)
        gdef[new] = 1
        made[new] = (name, move)

    for name, zone in LETTERS.items():
        g = glyf[name]
        zone = zone or tuple(g.xMin + part * (g.xMax - g.xMin) for part in (0.18, 0.80))
        for n in range(1, LENGTHS + 1):
            add(f"{name}.k{n}", name, stretcher(zone, n * STEP))

    for name in [SEEN_INI, *SEEN_MED]:
        final = seen_final(name)
        for n in range(LENGTHS + 1):
            end = f"{final}.k{n}" if n else final
            extra = max(0, n - 1) * STEP
            if name == SEEN_INI:
                if n:
                    add(f"{name}.k{n}", name, stretcher(SEEN_ZONE, n * STEP))
                add(end, name, stretcher(SEEN_ZONE, extra, 0, BOWL_JOIN), bowl=True)
                continue
            if n:
                add(f"{name}.k{n}", name, stretcher(SEEN_ZONE, n * STEP, SEEN_LIFT, ease=even),
                    glyph=medial_seen(font, name, n * STEP, (0, 0), False))
            add(end, name, stretcher(SEEN_ZONE, extra, SEEN_LIFT, BOWL_JOIN, ease=even),
                glyph=medial_seen(font, name, extra, BOWL_JOIN, True))

    glyf[USED] = copy.deepcopy(glyf[TATWEEL])
    hmtx[USED] = hmtx[TATWEEL]
    gdef[USED] = 3
    font.setGlyphOrder(font.getGlyphOrder())
    return made


def seen_final(name):
    """SeenIni.SWoutT2 -> SeenSep.SW, SeenMed.SWinAoutT2 -> SeenFin.SWinA"""
    return name.replace("outT2", "").replace("Ini", "Sep").replace("Med", "Fin")


def moved(anchor, move, entry=False):
    if anchor is None:
        return None
    a = copy.deepcopy(anchor)
    if entry:  # the letter before overlaps the unstretched right part, so it must move exactly as far
        a.XCoordinate, a.YCoordinate = a.XCoordinate + round(move.end[0]), a.YCoordinate + round(move.end[1])
        return a
    a.XCoordinate, a.YCoordinate = (round(v) for v in move(a.XCoordinate, a.YCoordinate))
    return a


def add_positions(font, made):
    """Gives each new shape the joins and dot positions of its original, moved with the stretch."""
    order = font.getReverseGlyphMap()
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for st in lookup.SubTable:
            st = getattr(st, "ExtSubTable", st)
            kind = type(st).__name__
            if kind == "CursivePos":
                cov, recs, field = st.Coverage, st.EntryExitRecord, None
            elif kind == "MarkBasePos":
                cov, recs, field = st.BaseCoverage, st.BaseArray.BaseRecord, "BaseAnchor"
            else:
                continue
            rows = dict(zip(cov.glyphs, recs))
            for new, (old, move) in made.items():
                if old not in rows:
                    continue
                r = copy.deepcopy(rows[old])
                if field:
                    r.BaseAnchor = [moved(a, move) for a in r.BaseAnchor]
                else:
                    r.EntryAnchor, r.ExitAnchor = moved(r.EntryAnchor, move, entry=True), moved(r.ExitAnchor, move)
                rows[new] = r
            cov.glyphs = sorted(rows, key=order.__getitem__)
            recs[:] = [rows[g] for g in cov.glyphs]


def insert_lookup(gsub, at, lookup):
    """Puts a lookup in the middle of the list, since order decides when it runs, and renumbers every reference."""
    seen = set()

    def shift(node):
        if id(node) in seen:
            return
        seen.add(id(node))
        if isinstance(node, (list, tuple)):
            for v in node:
                shift(v)
        elif isinstance(node, BaseTable):
            node.ensureDecompiled(recurse=True)
            if type(node).__name__ in ("SubstLookupRecord",):
                node.LookupListIndex += node.LookupListIndex >= at
            for v in list(vars(node).values()):
                shift(v)

    shift(gsub.LookupList)
    for rec in {id(r.Feature): r for r in gsub.FeatureList.FeatureRecord}.values():
        rec.Feature.LookupListIndex = [i + (i >= at) for i in rec.Feature.LookupListIndex]
    gsub.LookupList.Lookup.insert(at, lookup)


def mark_set(font, glyphs):
    sets = font["GDEF"].table.MarkGlyphSetsDef
    cov = otTables.Coverage()
    cov.glyphs = sorted(glyphs, key=font.getReverseGlyphMap().__getitem__)
    sets.Coverage.append(cov)
    sets.MarkSetCount = len(sets.Coverage)
    return len(sets.Coverage) - 1


def find_seen_rules(lookups):
    """Finds Noto's lookup for two seens in a row. Returns its index, the lookup that changes the letter before,
    the one for a word-initial seen, and [(letters before, lookup that gives the matching toothless seen)]."""
    for index, lookup in enumerate(lookups):
        pairs, before, initial = [], None, None
        for st in lookup.SubTable:
            st = getattr(st, "ExtSubTable", st)
            if type(st).__name__ != "ChainContextSubst" or st.Format != 3:
                break
            inputs = [set(c.glyphs) for c in st.InputCoverage]
            recs = {r.SequenceIndex: r.LookupListIndex for r in st.SubstLookupRecord}
            if not inputs or "SeenIni.outT2" not in inputs[-1]:
                continue
            if inputs == [{"SeenIni.outT2"}]:
                initial = recs[0]
            elif len(inputs) == 2 and "SeenIni.outT2" not in inputs[0] and set(recs) == {0, 1}:
                before = recs[0]
                pairs.append((inputs[0], recs[1]))
        if pairs and initial is not None:
            return index, before, initial, pairs
    raise SystemExit("the double-seen rules were not found")


def add_rules(font):
    gsub = font["GSUB"].table
    lookups = gsub.LookupList.Lookup
    added = []

    # The source merges each pair of tatweels into one, which would halve the count.
    for lookup in lookups:
        for st in lookup.SubTable:
            ligatures = getattr(getattr(st, "ExtSubTable", st), "ligatures", {})
            if TATWEEL in ligatures:
                ligatures[TATWEEL] = [l for l in ligatures[TATWEEL] if set(l.Component) != {TATWEEL}]
                if not ligatures[TATWEEL]:
                    del ligatures[TATWEEL]

    tatweels = mark_set(font, [TATWEEL])
    both = mark_set(font, [TATWEEL, USED])
    runs = range(1, MAX_RUN + 1)
    names = font.getGlyphOrder()
    gdef = font["GDEF"].table.GlyphClassDef.classDefs
    joins = {g for g in names if gdef.get(g) == 1 and ("Ini" in g or "Med" in g)}

    def chain(marks=None):
        b = ChainContextSubstBuilder(font, None)
        if marks is not None:
            b.lookupflag, b.markFilterSet = 0x10, marks
        return b

    # Make room right after the double-seen rules, so later spacing rules see the new shapes.
    index, *_ = find_seen_rules(lookups)
    insert_lookup(gsub, index + 1, None)
    index, before, initial, pairs = find_seen_rules(lookups)

    def add(builder):
        builder.lookup_index = len(lookups)
        lookups.append(builder.build())
        return builder

    def single(mapping):
        b = SingleSubstBuilder(font, None)
        b.mapping = mapping
        return add(b)

    toothless = lambda i: getattr(lookups[i].SubTable[0], "ExtSubTable", lookups[i].SubTable[0]).mapping
    ref = lambda i: SimpleNamespace(lookup_index=i)
    early = chain(tatweels)
    early.lookup_index = index + 1
    early.rules.append(ChainContextualRule([], [{"SeenIni.outT2"}], [{TATWEEL}], [[ref(initial)]]))
    # Noto's rules miss some variants of the letter before (as in نرگس, عیش). They take the same form as their plain shape.
    plain_to_low = dict(toothless(before))
    for letters, _ in pairs:
        for g in names:
            stem, sep, tail = g.partition("outT2")
            if sep and tail and g not in plain_to_low:
                for plain in (stem + "outT2", stem + "outT2tall", stem.replace("inT3", "inT2") + "outT2"):
                    if plain in letters and plain in plain_to_low:
                        plain_to_low[g] = plain_to_low[plain]
                        letters.add(g)
                        break
    low = single(plain_to_low)
    for letters, change in pairs:
        early.rules.append(ChainContextualRule([], [letters, {"SeenMed.inT2outT2"}], [{TATWEEL}], [[low], [ref(change)]]))
        final = single(dict.fromkeys(SEEN_FINALS, seen_final(toothless(change)["SeenMed.inT2outT2"])))
        for n in runs:
            early.rules.append(ChainContextualRule(
                [], [letters, *[{TATWEEL}] * n, set(SEEN_FINALS)], [], [[low], *[None] * n, [final]]))
    for n in runs:
        early.rules.append(ChainContextualRule([joins, *[{TATWEEL}] * n], [set(SEEN_FINALS)], [], [None]))
    alone_seen = single(dict.fromkeys(SEEN_FINALS, seen_final(SEEN_INI)))
    early.rules.append(ChainContextualRule([{TATWEEL}], [set(SEEN_FINALS)], [], [[alone_seen]]))
    lookups[index + 1] = early.build()
    added.append(index + 1)

    # Lengths of an initial or medial seen: count the tatweels after it and mark them as spent.
    seens = [SEEN_INI, *SEEN_MED]
    spend = single({TATWEEL: USED})
    grow = {n: single({g: f"{g}.k{n}" for g in seens}) for n in range(1, LENGTHS + 1)}
    after = chain(tatweels)
    for n in reversed(range(1, LENGTHS + 1)):
        after.rules.append(ChainContextualRule([], [set(seens), *[{TATWEEL}] * n], [], [[grow[n]], *[[spend]] * n]))
    added.append(add(after).lookup_index)
    rest = chain(both)
    rest.rules.append(ChainContextualRule([{USED}], [{TATWEEL}], [], [[spend]]))
    added.append(add(rest).lookup_index)

    beh_like = [g for g in LETTERS if "Fin" in g]
    finals = beh_like + [seen_final(g) for g in seens]
    to_length = {n: single({g: f"{g}.k{n}" for g in finals}) for n in range(1, LENGTHS + 1)}
    # A tatweel makes the shaper treat the letter as joined, even after ا د ر و. See the second rule.
    lengths = range(1, LENGTHS + 1)
    to_alone = single({f"{g}.k{n}": f"{g.split('Fin')[0]}Sep.k{n}" for g in beh_like for n in lengths})

    # Longest run first: the first rule that matches wins.
    count = ChainContextSubstBuilder(font, None)
    for n in reversed(lengths):
        count.rules.append(ChainContextualRule([{TATWEEL}] * n, [set(finals)], [], [[to_length[n]]]))
    added.append(add(count).lookup_index)

    # A letter with nothing joined before it takes the standalone shape. Marks are ignored here.
    alone = ChainContextSubstBuilder(font, None)
    alone.lookupflag = 8
    stretched = {f"{g}.k{n}" for g in beh_like for n in lengths}
    alone.rules.append(ChainContextualRule([joins], [stretched], [], [None]))
    alone.rules.append(ChainContextualRule([], [stretched], [], [[to_alone]]))
    added.append(add(alone).lookup_index)

    gsub.LookupList.LookupCount = len(lookups)
    hosts = [r for r in gsub.FeatureList.FeatureRecord if r.FeatureTag == "rlig"]
    if not hosts:
        raise SystemExit("no rlig feature: " + str({r.FeatureTag for r in gsub.FeatureList.FeatureRecord}))
    for r in {id(r.Feature): r for r in hosts}.values():
        r.Feature.LookupListIndex = sorted(set(r.Feature.LookupListIndex) | set(added))
        r.Feature.LookupCount = len(r.Feature.LookupListIndex)


def rename(font):
    name = font["name"]
    ps = FAMILY.replace(" ", "")
    for rec in list(name.names):
        if rec.nameID in (16, 17, 21, 22, 25) or rec.langID not in (0x409, 0):
            name.removeNames(rec.nameID, rec.platformID, rec.platEncID, rec.langID)
    version = "Version 0.001; test build"
    values = {1: FAMILY, 2: "Regular", 3: f"0.001;{ps}-Regular", 4: f"{FAMILY} Regular", 5: version, 6: f"{ps}-Regular",
              10: "Test font. Noto Nastaliq Urdu with stretched final letters added. Not an official Noto font."}
    for k, v in values.items():
        name.setName(v, k, 3, 1, 0x409)
    name.removeNames(nameID=7)  # Noto trademark notice does not apply to a modified font
    font["head"].fontRevision = 0.001


def main():
    font = instantiateVariableFont(TTFont(SOURCE), {"wght": 400})
    made = add_glyphs(font)
    add_positions(font, made)
    add_rules(font)
    rename(font)
    OUT.mkdir(exist_ok=True)
    font.save(OUT / "UrduKashidaNastaliq-Regular.ttf")
    font.flavor = "woff2"
    font.save(OUT / "UrduKashidaNastaliq-Regular.woff2")
    print(f"{len(made)} stretched shapes")


if __name__ == "__main__":
    main()
