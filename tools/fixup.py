#!/usr/bin/env python3
"""Manual corrections for out__ত্রিভুজ.json after visual verification.

Verified against the rendered pages (view/crop-*.png):
  Q1  - option first line merged into the question text
  Q12 - explanation formula leaked into option গ; source typo 6x135 -> 8x135
  Q13 - angle signs out of order, stray "∠ ∠" in option ঘ
  Q14 - angle signs out of order
  Q15 - angle signs out of order
  Q16 - angle signs out of order, stray "∠" in option গ
  Q17 - no bold span found; correct answer is খ (pi/9); math-italic pi
  Q32 - angle signs out of order
"""
import glob
import json

path = glob.glob('out__*.json')[0]
qs = json.load(open(path, encoding='utf-8'))
by = {q['num']: q for q in qs}

FIXES = {
    '১': {
        'q': '১. ত্রিভুজ হওয়ার শর্ত কি?',
        'options': [
            'যে কোনো ২ বাহুর দৈর্ঘ্যের যোগফল ৩য় বাহু অপেক্ষা ক্ষুদ্রতর',
            'যে কোনো ২ বাহুর দৈর্ঘ্যের যোগফল ৩য় বাহুর দৈর্ঘ্য অপেক্ষা বৃহত্তর',
            '৩টি বাহুর দৈর্ঘ্য সমান',
            '১টি কোণ সমকোণ',
        ],
        'correct': 1,
    },
    '১২': {
        'options': ['১৬', '১২', '৮', '৪'],
        'explanation': (
            'অন্তঃস্থ কোণ = (𝑛−২)×১৮০°/𝑛 = (৮−২)×১৮০°/৮ = ১৩৫°। '
            '∴ কোণসমূহের সমষ্টি = ৮ × ১৩৫° = ১০৮০° = ১২ সমকোণ [১ সমকোণ = ৯০°]'
        ),
    },
    '১৩': {
        'q': '১৩. ত্রিভুজের AB = AC এবং ∠BAC = 80° হলে ∠ABC কত?',
        'options': ['20°', '50°', '80°', '100°'],
        'explanation': (
            'প্রশ্নানুযায়ী, AB = AC তাই, ∠ABC = ∠ACB হবে। '
            'কিন্তু ∠BAC = 80° বলে ⇒ ∠ABC + ∠ACB = 100° হবে '
            '⇒ 2∠ABC = 100° ⇒ ∠ABC = 100°/2 = 50°'
        ),
    },
    '১৪': {
        'q': ('১৪. ত্রিভুজের ∠ABC = 45°, ∠BAC = 60° এবং BC বাহুকে D '
              'পর্যন্ত বর্ধিত করা হলে ∠ACD = কত?'),
        'explanation': (
            'আমরা জানি, ত্রিভুজের যেকোনো একটি বাহুকে বর্ধিত করলে যে বহিঃস্থ '
            'কোণ উৎপন্ন হয়, তা বিপরীত অন্তঃস্থ কোণদ্বয়ের সমষ্টির সমান। '
            'কাজেই ∠ACD = ∠ABC + ∠BAC = 45° + 60° = 105°'
        ),
    },
    '১৫': {
        'q': '১৫. ত্রিভুজের ∠A = 60°, ∠B = 80°, ∠C = কত?',
        'explanation': (
            'ত্রিভুজের তিন কোণের সমষ্টি দুই সমকোণ বা ১৮০°। '
            '⇒ ∠C = 180° − (60° + 80°) ⇒ ∠C = 180° − 140° ∴ ∠C = 40°'
        ),
    },
    '১৬': {
        'q': ('১৬. নিচের চিত্রে ∠B = 75° এবং ∠ACE = 150° হলে '
              '∠A কোণের মান কত?'),
        'options': ['30°', '45°', '75°', '105°'],
        'explanation': (
            'এখানে, ∠ACE = 150° ∴ ∠ACB = 180° − 150° = 30°। '
            'আবার, ∠ABC = 75°। '
            'সুতরাং, ∠A = 180° − ∠ABC − ∠ACB = 180° − 75° − 30° = 75°'
        ),
    },
    '১৭': {
        'correct': 1,
        'options': ['π/6', 'π/9', 'π/12', 'কোনটিই নয়'],
        'explanation': (
            'জানা আছে, ত্রিভুজের তিন কোণের সমষ্টি = 180°। '
            'অর্থাৎ 70° + 90° + তৃতীয় কোণ = 180° বা, '
            'তৃতীয় কোণ = 180° − 160° ∴ তৃতীয় কোণ = 20° '
            '⇒ 20° = 20 × π/180 রেডিয়ান = π/9 রেডিয়ান'
        ),
    },
    '৩২': {
        'q': ('৩২. ∠A ও ∠B পরস্পর পূরক এবং কোণ দুটির অনুপাত ৩:২ হলে '
              '∠A এর মান কত?'),
        'explanation': (
            'আমরা জানি, দুটি কোণের সমষ্টি ৯০° হলে কোণ দুটিকে পরস্পরের '
            'পূরক কোণ বলা হয়। যেহেতু ∠A ও ∠B পরস্পর পূরক এবং তাদের '
            'অনুপাত = ৩:২, ধরি ∠A = 3x, ∠B = 2x। '
            '∴ 3x + 2x = 90° ⇒ 5x = 90° ⇒ x = 18° ∴ ∠A = 3x = 3 × 18° = 54°'
        ),
    },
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
MATH_ITALIC = set('𝛼𝛽𝛾𝛿𝜀𝜁𝜂𝜃𝜄𝜅𝜆𝜇𝜈𝜉𝜋𝜌𝜍𝜏𝜙𝜒𝜓𝜔')
for q in qs:
    if len(q['options']) != 4:
        errs.append((q['num'], 'opt-count', len(q['options'])))
    if q['correct'] is None or not 0 <= q['correct'] < 4:
        errs.append((q['num'], 'correct', q['correct']))
    for name, val in [('q', q['q']), ('expl', q['explanation'])] + \
                     [(f'opt{i}', o) for i, o in enumerate(q['options'])]:
        if set(val) & MATH_ITALIC:
            errs.append((q['num'], name, 'math-italic'))
        if name.startswith('opt') and '∠' in val:
            errs.append((q['num'], name, 'stray-angle'))
    if q['q'].count('যে কোনো') > 1:
        errs.append((q['num'], 'dup-phrase'))
print('post-check errors:', errs if errs else 'NONE')
print('total questions:', len(qs))
