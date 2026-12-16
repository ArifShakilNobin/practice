#!/usr/bin/env python3
"""Extract MCQ questions from the w3classroom-style two-column PDFs.

Sources
-------
* `pdftotext -bbox-layout` -> clean Bengali text + word bounding boxes
* `pdftohtml -xml -i`      -> garbled text but reliable <b> (bold) markers

The PDF marks the CORRECT option in bold; bold spans live in pdftohtml
coordinate space which equals bbox space * 1.5 (verified empirically).

Layout per page: two question columns; each question column has two option
sub-columns.  Option letters (ক খ গ ঘ) anchor their option; the text segments
belonging to an option are assigned by sub-column + vertical proximity.
"""
import glob
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from html import unescape

import numpy as np
from PIL import Image

WORK = os.path.dirname(os.path.abspath(__file__))
PDF_DIR = "/home/nobin/Downloads"
SCALE = 1.5
OPT_LETTERS = ("ক", "খ", "গ", "ঘ", "ঙ")
ROW_TOL = 5.0
TAG_GAP = 12.0
LETTER_ABOVE = 10.0  # how far a text line may start above its letter

RENDER_DPI = 600
# poppler's text layer contains phantom spaces: it reports "ফু টে" although the
# glyphs touch on the rendered page.  Real word spaces measure >= ~1.9pt of
# white, phantom ones are < 0.3pt, so 1.0pt separates the two safely.
JOIN_GAP_PT = 1.0
# phantom spaces always sit within a space-width of each other; skip pairs
# that are obviously separated (also keeps rulers/borders out of the test)
MAX_JOIN_BBOX_GAP = 8.0

FOOTER_RE = re.compile(
    r"w\s*3\s*classroom|about:blank|এই প্রশ্ন সমাধান|উৎস:\s*w", re.I
)


def local(tag):
    return tag.split("}")[-1]


# ---------------------------------------------------------------- bbox side
def parse_bbox(path):
    root = ET.parse(path).getroot()
    pages = []
    for page in [e for e in root.iter() if local(e.tag) == "page"]:
        w, h = float(page.get("width")), float(page.get("height"))
        words = []
        for wd in [e for e in page.iter() if local(e.tag) == "word"]:
            if wd.text is None or not wd.text.strip():
                continue
            words.append(
                {
                    "t": wd.text,
                    "x0": float(wd.get("xMin")),
                    "x1": float(wd.get("xMax")),
                    "y0": float(wd.get("yMin")),
                    "y1": float(wd.get("yMax")),
                }
            )
        pages.append({"w": w, "h": h, "words": words})
    return pages


def to_rows(words, ytol=ROW_TOL):
    """Group words on the same visual row; return rows sorted by y."""
    ws = sorted(words, key=lambda w: (w["y0"], w["x0"]))
    rows, cur, cur_y = [], [], None
    for w in ws:
        if cur_y is None or w["y0"] - cur_y <= ytol:
            cur_y = w["y0"] if cur_y is None else cur_y
            cur.append(w)
        else:
            rows.append(cur)
            cur, cur_y = [w], w["y0"]
    if cur:
        rows.append(cur)
    out = []
    for r in rows:
        r.sort(key=lambda w: w["x0"])
        out.append(
            {
                "y0": min(w["y0"] for w in r),
                "y1": max(w["y1"] for w in r),
                "x0": min(w["x0"] for w in r),
                "x1": max(w["x1"] for w in r),
                "w": r,
                "text": " ".join(w["t"] for w in r),
            }
        )
    out.sort(key=lambda r: r["y0"])
    return out


# ------------------------------------------------------- rendered-pixel side
def render_pages(pdf, base):
    """Rasterise every page once (cached on disk) to measure real ink gaps."""
    outdir = os.path.join(WORK, f"render__{base}")
    pages = sorted(glob.glob(os.path.join(outdir, "p-*.png")))
    if not pages:
        os.makedirs(outdir, exist_ok=True)
        subprocess.run(
            [
                "pdftoppm",
                "-r",
                str(RENDER_DPI),
                "-gray",
                "-png",
                pdf,
                os.path.join(outdir, "p"),
            ],
            check=True,
            capture_output=True,
        )
        pages = sorted(glob.glob(os.path.join(outdir, "p-*.png")))
    return pages


def ink_gap_pt(img, a, b, scale):
    """Visible white gap (in pt) between two words on the same line.

    Works on ink runs: Bengali glyph ink overflows poppler's word boxes, so a
    box midpoint is unreliable.  Instead find the ink runs of each word and
    measure the white between them (0 when they share a run = touching).
    Returns None when the measurement is not trustworthy.
    """
    y0 = int(max(a["y0"], b["y0"]) * scale)
    y1 = int(min(a["y1"], b["y1"]) * scale) + 1
    x0 = int(min(a["x0"], b["x0"]) * scale)
    x1 = int(max(a["x1"], b["x1"]) * scale) + 1
    if y1 <= y0 or x1 <= x0:
        return None
    band = img[y0:y1, x0:x1]
    if band.size == 0:
        return None
    ink = (band < 128).any(axis=0)
    runs, st = [], None
    for i, v in enumerate(ink):
        if v and st is None:
            st = i
        elif not v and st is not None:
            runs.append((st, i - 1))
            st = None
    if st is not None:
        runs.append((st, len(ink) - 1))
    if not runs:
        return None

    def pt(px):
        return px / scale + x0 / scale

    def belonging(lo, hi, prefer_end):
        """ink runs overlapping the word's box (pt), nearest fallback."""
        hit = [r for r in runs if pt(r[1]) >= lo and pt(r[0]) <= hi]
        if not hit:
            dist = min(
                abs(pt(r[1]) - lo) if pt(r[1]) < lo else abs(pt(r[0]) - hi)
                for r in runs
            )
            if dist > 4.0:
                return None
            hit = [
                min(
                    runs,
                    key=lambda r: abs(pt(r[1]) - lo)
                    if pt(r[1]) < lo
                    else abs(pt(r[0]) - hi),
                )
            ]
        return hit[-1] if prefer_end else hit[0]

    ra = belonging(a["x0"], a["x1"], prefer_end=True)
    rb = belonging(b["x0"], b["x1"], prefer_end=False)
    if ra is None or rb is None:
        return None
    if ra is rb:
        return 0.0
    gap = pt(rb[0]) - pt(ra[1])
    return max(0.0, gap)


def merge_touching(rows, img, scale):
    """Join consecutive words whose glyphs touch on the rendered page."""
    for r in rows:
        merged = []
        for w in r["w"]:
            if merged:
                prev = merged[-1]
                if w["x0"] - prev["x1"] <= MAX_JOIN_BBOX_GAP:
                    gap = ink_gap_pt(img, prev, w, scale)
                    if gap is not None and gap < JOIN_GAP_PT:
                        prev["t"] += w["t"]
                        prev["x1"] = max(prev["x1"], w["x1"])
                        prev["y0"] = min(prev["y0"], w["y0"])
                        prev["y1"] = max(prev["y1"], w["y1"])
                        continue
            merged.append(w)
        r["w"] = merged
        r["x0"] = min(w["x0"] for w in merged)
        r["x1"] = max(w["x1"] for w in merged)
        r["text"] = " ".join(w["t"] for w in merged)
    return rows


# ------------------------------------------------------------ pdftohtml side
def parse_bold(path):
    xml = open(path, encoding="utf-8").read()
    out = {}
    for idx, (_, body) in enumerate(re.findall(r'<page number="(\d+)"[^>]*>(.*?)</page>', xml, re.S)):
        spans = []
        for m in re.finditer(
            r'<text top="(\d+)" left="(\d+)" width="(\d+)" height="(\d+)"[^>]*>(.*?)</text>',
            body,
            re.S,
        ):
            top, left, w, h = (int(m.group(i)) for i in range(1, 5))
            inner = m.group(5)
            if "<b>" not in inner and "<strong>" not in inner:
                continue
            text = unescape(re.sub(r"<[^>]+>", "", inner)).strip()
            spans.append({"top": top, "left": left, "right": left + w, "bottom": top + h, "t": text})
        out[idx] = spans
    return out


# ------------------------------------------------------------------- helpers
BEN = "০১২৩৪৫৬৭৮৯"
QNUM_RE = re.compile(r"^(?:[%s]|\d{1,3})\.$" % BEN)


def is_footer(row):
    return bool(FOOTER_RE.search(row["text"]))


def row_has_letter(row, valid_xs):
    return any(
        len(w["t"]) == 1 and w["t"] in OPT_LETTERS and round(w["x0"], 1) in valid_xs
        for w in row["w"]
    )


def cluster_letters(letter_words, gap=20.0):
    """Group option letters by x into sub-columns; returns [(minx, [words])]."""
    xs = sorted(set(round(w["x0"], 1) for w in letter_words))
    if not xs:
        return []
    groups, cur = [], [xs[0]]
    for x in xs[1:]:
        if x - cur[-1] <= gap:
            cur.append(x)
        else:
            groups.append(cur)
            cur = [x]
    groups.append(cur)
    return [(g[0], [w for w in letter_words if round(w["x0"], 1) in g]) for g in groups]


def valid_letter_x(words, min_group=2):
    """x positions that really are option-letter columns.

    A stray single-character word (e.g. a story titled 'ক' inside a question)
    forms a cluster of its own and is rejected.
    """
    groups = cluster_letters([w for w in words if len(w["t"]) == 1 and w["t"] in OPT_LETTERS])
    ok = set()
    for minx, members in groups:
        if len(members) >= min_group:
            ok.update(round(w["x0"], 1) for w in members)
    return ok


# ------------------------------------------------------------------- parse
def parse_block(rows, spans, margin, valid_xs):
    """rows: list of row dicts for one question block."""
    flags = []

    # drop footers
    rows = [r for r in rows if not is_footer(r)]
    if not rows:
        return None

    # ---- header: question text + optional exam tag ------------------------
    head = rows[0]
    words = head["w"]
    # split off the exam tag (trailing word group after a wide gap)
    tag_words, q_words = [], [words[0]]
    if len(words) > 1:
        best_gap, cut = 0.0, None
        for a, b in zip(words, words[1:]):
            g = b["x0"] - a["x1"]
            if g > best_gap:
                best_gap, cut = g, b
        if best_gap > TAG_GAP:
            idx = words.index(cut)
            q_words, tag_words = words[:idx], words[idx:]
    exam_tag = " ".join(w["t"] for w in tag_words)
    q_segs = list(q_words)

    # ---- boundaries -------------------------------------------------------
    ex_start = None
    for i, r in enumerate(rows):
        if i == 0:
            continue
        if r["w"][0]["t"].lstrip().startswith("ব্যাখ্যা"):
            ex_start = i
            break
    limit = ex_start if ex_start is not None else len(rows)

    opt_start = None
    for i in range(1, limit):
        r = rows[i]
        # question text always starts at the column margin; option rows do not
        if r["w"][0]["x0"] > margin + 1.5 and row_has_letter(r, valid_xs):
            opt_start = i
            break

    q_end = opt_start if opt_start is not None else limit
    for i in range(1, q_end):
        q_segs.extend(rows[i]["w"])
    q_text = re.sub(r"\s+", " ", " ".join(w["t"] for w in q_segs)).strip()

    # ---- option region ----------------------------------------------------
    opt_end = limit
    opt_words = []
    for r in rows[q_end:opt_end]:
        opt_words.extend(r["w"])

    letters = [
        w
        for w in opt_words
        if len(w["t"]) == 1 and w["t"] in OPT_LETTERS and round(w["x0"], 1) in valid_xs
    ]
    letter_ids = {id(w) for w in letters}
    texts = [w for w in opt_words if id(w) not in letter_ids]

    opts = []  # ordered list of dicts
    if letters:
        clusters = cluster_letters(letters)
        # canonical order: by (cluster index, y)
        order = []
        for ci, (_, words_c) in enumerate(clusters):
            for w in sorted(words_c, key=lambda z: z["y0"]):
                order.append((ci, w))
        order.sort(key=lambda t: (t[0], t[1]["y0"]))
        # stable reading order: cluster 0 top->bottom, then cluster 1 ...
        # but the PDF reads ক খ / গ ঘ (row-major). Re-derive row-major order.
        opts = [
            {"letter": w["t"], "cluster": ci, "words": [], "rect": None, "_ly": w["y0"], "_lx": w["x0"]}
            for ci, w in order
        ]
        # assign text words
        mins = [c[0] for c in clusters]
        for w in texts:
            ci = sum(1 for m in mins if m < w["x0"]) - 1
            ci = max(0, min(ci, len(clusters) - 1))
            letter_opts = [o for o in opts if o["cluster"] == ci]
            letter_opts.sort(key=lambda o: o["_ly"])
            pick = None
            for o in letter_opts:
                if o["_ly"] <= w["y0"] + LETTER_ABOVE:
                    pick = o
            if pick is None:
                pick = letter_opts[0]
            pick["words"].append(w)
        for o in opts:
            if o["words"]:
                xs0 = [w["x0"] for w in o["words"]]
                xs1 = [w["x1"] for w in o["words"]]
                ys0 = [w["y0"] for w in o["words"]]
                ys1 = [w["y1"] for w in o["words"]]
                o["rect"] = (min(xs0), min(ys0), max(xs1), max(ys1))
                o["text"] = re.sub(r"\s+", " ", " ".join(w["t"] for w in o["words"])).strip()
            else:
                o["rect"] = None
                o["text"] = ""

    # row-major display order (ক খ গ ঘ ...)
    opts = sort_row_major(opts)

    # ---- explanation ------------------------------------------------------
    expl = ""
    if ex_start is not None:
        parts, prev_y = [], None
        for r in rows[ex_start:]:
            # page furniture (site promo block, page numbers) follows a clear
            # vertical gap after the real explanation
            if prev_y is not None and r["y0"] - prev_y > 20:
                break
            if not is_footer(r):
                parts.append(r["text"])
            prev_y = r["y0"]
        expl = re.sub(r"\s+", " ", " ".join(parts)).strip()
        expl = re.sub(r"^ব্যাখ্যা:\s*", "", expl)

    # ---- correct answer ---------------------------------------------------
    correct = None
    if len(opts) not in (4, 5):
        flags.append(f"option-count={len(opts)}")
    for oi, o in enumerate(opts):
        if not o["rect"]:
            continue
        x0, y0, x1, y1 = o["rect"]
        px0, py0, px1, py1 = x0 * SCALE, y0 * SCALE, x1 * SCALE, y1 * SCALE
        hits = [
            s
            for s in spans
            if s["t"].strip() not in OPT_LETTERS
            and min(s["bottom"], py1 + 4) - max(s["top"], py0 - 4) > 6
            and min(s["right"], px1 + 4) - max(s["left"], px0 - 4) > 6
        ]
        if hits:
            if correct is not None:
                flags.append("MULTI")
                break
            correct = oi
    if correct is None and not flags:
        flags.append("NO-BOLD")

    q = {
        "num": head["w"][0]["t"].rstrip("."),
        "q": q_text,
        "options": [o["text"] for o in opts],
        "correct": correct,
        "examTag": exam_tag,
        "explanation": expl,
    }
    if flags:
        q["_flag"] = ";".join(flags)
        q["_debug"] = [
            {"letter": o["letter"], "text": o["text"][:45], "rect": o["rect"]} for o in opts
        ]
    return q


def sort_row_major(opts):
    """Order options the way a human reads them: row by row, left then right.

    Letters come out cluster-major (all of sub-column 0, then sub-column 1).
    Options sitting on the same visual line share the same text-top, so band
    by that and sort each band by sub-column.
    """
    if len(opts) <= 1:
        return opts

    def top(o):
        if o["rect"]:
            return o["rect"][1]
        return o.get("_ly") or 0

    items = sorted(opts, key=top)
    bands, cur, cur_y = [], [], None
    for o in items:
        y = top(o)
        if cur_y is None or y - cur_y <= 8:
            cur_y = y if cur_y is None else cur_y
            cur.append(o)
        else:
            bands.append(cur)
            cur, cur_y = [o], y
    if cur:
        bands.append(cur)
    out = []
    for b in bands:
        out.extend(sorted(b, key=lambda o: o["cluster"]))
    return out


def extract(pdf):
    base = os.path.splitext(os.path.basename(pdf))[0]
    bbox_xml = os.path.join(WORK, f"bbox__{base}.xml")
    px_xml = os.path.join(WORK, f"px__{base}.xml")
    subprocess.run(["pdftotext", "-bbox-layout", pdf, bbox_xml], check=True, capture_output=True)
    with open(px_xml, "w", encoding="utf-8") as fh:
        subprocess.run(
            ["pdftohtml", "-xml", "-i", "-stdout", pdf],
            stdout=fh,
            stderr=subprocess.DEVNULL,
            check=True,
        )

    pages = parse_bbox(bbox_xml)
    bolds = parse_bold(px_xml)
    raster = render_pages(pdf, base)
    questions, warnings = [], []

    for pno, page in enumerate(pages):
        half = page["w"] / 2.0
        spans = bolds.get(pno, [])
        img = None
        if pno < len(raster):
            img = np.asarray(Image.open(raster[pno]).convert("L"))
        for cno in (0, 1):
            words = [w for w in page["words"] if (w["x0"] < half) == (cno == 0)]
            rows = to_rows(words)
            if img is not None:
                rows = merge_touching(rows, img, RENDER_DPI / 72.0)
            starts = [
                i
                for i, r in enumerate(rows)
                if r["w"] and QNUM_RE.match(r["w"][0]["t"]) and not is_footer(r)
            ]
            if not starts:
                continue
            # column margin = where question text starts (median of block headers)
            hdr_x = sorted(rows[s]["w"][0]["x0"] for s in starts)
            margin = hdr_x[len(hdr_x) // 2]
            # x positions that really are option-letter columns
            valid_xs = valid_letter_x([w for r in rows[starts[0] :] for w in r["w"]])
            for si, s in enumerate(starts):
                e = starts[si + 1] if si + 1 < len(starts) else len(rows)
                block = rows[s:e]
                try:
                    q = parse_block(block, spans, margin, valid_xs)
                except Exception as exc:  # noqa: BLE001
                    warnings.append(f"page{pno+1} col{cno} row{s}: {exc!r}")
                    continue
                if q is None:
                    continue
                q["_page"] = pno + 1
                questions.append(q)
    return questions, warnings


def main():
    pdfs = sorted(glob.glob(os.path.join(PDF_DIR, "*MCQ প্রশ্ন উত্তর অনুশীলন - PDF.pdf")))
    only = sys.argv[1:] or None
    for pdf in pdfs:
        name = os.path.basename(pdf).replace(" MCQ প্রশ্ন উত্তর অনুশীলন - PDF.pdf", "")
        if only and not any(a in name for a in only):
            continue
        qs, warns = extract(pdf)
        flagged = [q for q in qs if q.get("_flag")]
        print(f"\n=== {name}: {len(qs)} questions, {len(flagged)} flagged, {len(warns)} errors")
        for w in warns:
            print("   !", w)
        for q in flagged:
            print("   ? num=%s flag=%s q=%s" % (q["num"], q["_flag"], q["q"][:55]))
            for d in q.get("_debug", []):
                print("        ", d)
        with open(os.path.join(WORK, f"out__{name}.json"), "w", encoding="utf-8") as fh:
            json.dump(qs, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
