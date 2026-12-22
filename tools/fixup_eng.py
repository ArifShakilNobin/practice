#!/usr/bin/env python3
"""Manual corrections for out__English literature.json after visual verification.

Verified against the rendered pages (render__.../p-*.png, 600dpi):
  Q357 - no bold span in the source (source defect); the ব্যাখ্যা names the
         answer explicitly: ঘ 'shattered visage' -> correct = 3
"""
import json

path = 'out__English literature.json'
qs = json.load(open(path, encoding='utf-8'))
by = {q['num']: q for q in qs}

FIXES = {
    '৩৫৭': {'correct': 3},
}

applied = 0
for num, fix in FIXES.items():
    q = by[num]
    for k, v in fix.items():
        q[k] = v
    applied += 1

json.dump(qs, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'applied fixes to {applied} questions in {path}')

# ---- post-checks ----
errs = []
for q in qs:
    if len(q['options']) not in (4, 5):
        errs.append((q['num'], 'opt-count', len(q['options'])))
    if q['correct'] is None or not 0 <= q['correct'] < len(q['options']):
        errs.append((q['num'], 'correct', q['correct']))
    if not q['explanation'].strip():
        errs.append((q['num'], 'empty-explanation'))
print('post-check errors:', errs if errs else 'NONE')
print('total questions:', len(qs))
