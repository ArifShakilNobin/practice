#!/usr/bin/env python3
"""Build /home/nobin/Project/bcs-portal from Bcs.html + the extracted PDF questions.

* keeps `Bcs.html` untouched
* splits the inline `BCS_SUBJECTS` data block into data/*.json (one file per subject)
* merges the 672 PDF-extracted questions into their topics (deduplicated)
* rewrites index.html so it loads the JSON at runtime
"""
import glob
import json
import os
import re
import unicodedata

PDFX = os.path.dirname(os.path.abspath(__file__))
SRC = os.environ.get("BCS_SRC", "/home/nobin/Project/Bcs.html")
OUT = os.environ.get("BCS_OUT", "/home/nobin/Project/bcs-portal")

NEW_TOPICS = {
    "আখতারুজ্জামান ইলিয়াস": {
        "id": "akhtaruzzaman-ilyas",
        "name": "আখতারুজ্জামান ইলিয়াস",
        "description": "খোয়াবনামা, চিলেকোঠার সেপাই, দোজখের ওম, ছোটগল্প ও জীবনী",
        "prefix": "ak",
        "subject": "bangla",
    },
    "ফররুখ আহমদ": {
        "id": "farukh-ahmad",
        "name": "ফররুখ আহমদ",
        "description": "পাঞ্জেরী, সাত সাগরের মাঝি, কবিতা, উপন্যাস ও প্রবন্ধ",
        "prefix": "fa",
        "subject": "bangla",
    },
    "ড. মুহম্মদ শহীদুল্লাহ": {
        "id": "muhammad-shahidullah",
        "name": "ড. মুহম্মদ শহীদুল্লাহ",
        "description": "বাংলা ভাষার ইতিবৃত্ত, চর্যাপদ, ভাষাতত্ত্ব ও গবেষণাগ্রন্থ",
        "prefix": "shahid",
        "subject": "bangla",
    },
    "ত্রিভুজ": {
        "id": "tribhuj",
        "name": "ত্রিভুজ",
        "description": "ত্রিভুজের প্রকৃতি, কোণ, বাহু, অনুপাত ও কেন্দ্রসমূহ",
        "prefix": "tri",
        "subject": "math",
    },
    "চতুর্ভুজ": {
        "id": "chaturbhuj",
        "name": "চতুর্ভুজ",
        "description": "চতুর্ভুজের প্রকারভেদ, কোণ, বাহু, কর্ণ ও ক্ষেত্রফল",
        "prefix": "chb",
        "subject": "math",
    },
}

# extracted PDF name -> existing topic id (None => create new topic)
PDF_TOPIC = {
    "মানিক বন্দ্যোপাধ্যায়": "manik-bandyopadhyay",
    "প্রমথ চৌধুরী": "pramatha-chowdhury",
    "রবীন্দ্রনাথ ঠাকুর": "rabindranath-tagore",
    "বাংলা সাহিত্যের প্রাচীন যুগ": "bangla-prachin-yug",
    "বাংলা সাহিত্যের ইতিহাস বিষয়ক গ্রন্থ": "bangla-itihas-granth",
    "English literature": "eng-lit",
    **{k: v["id"] for k, v in NEW_TOPICS.items()},
}


def norm(text):
    text = unicodedata.normalize("NFC", text or "")
    return re.sub(r"[^ঀ-৿A-Za-z0-9]+", "", text).lower()


def main():
    existing_candidates = [
        os.path.join(PDFX, "site", "existing.json"),
        os.path.join(PDFX, "bcs-html-data.json"),
    ]
    existing_path = next((p for p in existing_candidates if os.path.exists(p)), None)
    if existing_path is None:
        raise SystemExit(
            "Bcs.html-এর ডেটা পাওয়া যায়নি; যেকোনো একটি ফাইল তৈরি করুন:\n  "
            + "\n  ".join(existing_candidates)
        )
    subjects = json.load(open(existing_path, encoding="utf-8"))
    subjects_by_id = {s["id"]: s for s in subjects}
    topics_by_id = {t["id"]: t for s in subjects for t in s["topics"]}

    # create the new topics in their respective subjects
    for meta in NEW_TOPICS.values():
        if meta["id"] not in topics_by_id:
            topic = {
                "id": meta["id"],
                "name": meta["name"],
                "description": meta["description"],
                "questions": [],
            }
            subjects_by_id[meta["subject"]]["topics"].append(topic)
            topics_by_id[meta["id"]] = topic

    # index of every existing question id (must stay globally unique)
    used_ids = set()
    for s in subjects:
        for t in s["topics"]:
            for q in t["questions"]:
                used_ids.add(q["id"])

    stats = []
    conflicts = []
    pdf_topic = {unicodedata.normalize("NFC", k): v for k, v in PDF_TOPIC.items()}
    for path in sorted(glob.glob(os.path.join(PDFX, "out__*.json"))):
        name = unicodedata.normalize("NFC", os.path.basename(path)[5:-5])
        topic_id = pdf_topic[name]
        topic = topics_by_id[topic_id]
        prefix = None
        for meta in NEW_TOPICS.values():
            if meta["id"] == topic_id:
                prefix = meta["prefix"]
        if prefix is None:
            nums = [
                int(m.group(2))
                for q in topic["questions"]
                for m in [re.match(r"([a-z]+)-(\d+)$", q["id"])]
                if m
            ]
            prefixes = {re.match(r"([a-z]+)-\d+$", q["id"]).group(1)
                        for q in topic["questions"]
                        if re.match(r"[a-z]+-\d+$", q["id"])}
            if len(prefixes) == 1:
                prefix = prefixes.pop()
                nxt = (max(nums) + 1) if nums else 1
            else:
                raise SystemExit(f"cannot infer id prefix for topic {topic_id}")
        else:
            nxt = 1
            while f"{prefix}-{nxt:02d}" in used_ids:
                nxt += 1

        seen = {}  # (stem, sorted options) -> existing item
        seen_ans = {}  # (sorted options, answer) -> [stems]
        for q in topic["questions"]:
            s = norm(q["question"])
            osig = tuple(sorted(norm(o) for o in q["options"]))
            seen[(s, osig)] = q
            seen_ans.setdefault((osig, norm(q["options"][q["correctIndex"]])), []).append(s)

        added = dup = 0
        for raw in json.load(open(path, encoding="utf-8")):
            qtext = raw["q"].strip()
            num_prefix = raw["num"] + "."
            if qtext.startswith(num_prefix):
                qtext = qtext[len(num_prefix):].lstrip()
            options = [o.strip() for o in raw["options"]]
            correct = raw["correct"]
            stem = norm(qtext)
            osig = tuple(sorted(norm(o) for o in options))
            ansig = norm(options[correct])
            if (stem, osig) in seen:
                dup += 1
                old = seen[(stem, osig)]
                if norm(old["options"][old["correctIndex"]]) != ansig:
                    conflicts.append((topic_id, raw["num"], qtext[:60],
                                      old["options"][old["correctIndex"]],
                                      options[correct]))
                continue
            # same options + same answer but reworded stem -> near duplicate
            if any(stem in other or other in stem
                   for other in seen_ans.get((osig, ansig), [])):
                dup += 1
                continue
            while True:
                qid = f"{prefix}-{nxt:02d}"
                nxt += 1
                if qid not in used_ids:
                    break
            used_ids.add(qid)
            item = {
                "id": qid,
                "question": qtext,
                "options": options,
                "correctIndex": correct,
                "examTag": raw["examTag"].strip(),
                "explanation": raw["explanation"].strip(),
            }
            topic["questions"].append(item)
            seen[(stem, osig)] = item
            seen_ans.setdefault((osig, ansig), []).append(stem)
            added += 1
        stats.append((name, topic_id, added, dup))

    # ---------------------------------------------------------------- write
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    for s in subjects:
        n = sum(len(t["questions"]) for t in s["topics"])
        with open(os.path.join(OUT, "data", f"{s['id']}.json"), "w", encoding="utf-8") as fh:
            json.dump([s], fh, ensure_ascii=False, separators=(",", ":"))
        print(f"data/{s['id']}.json  topics={len(s['topics']):2d}  questions={n}")

    build_index_html(subjects)
    write_aux_files()

    print("\nmerged:")
    for name, topic, added, dup in stats:
        print(f"  {name:32s} -> {topic:26s} +{added:3d} (dup skipped {dup})")
    print(f"\nconflicts (same question, different answer): {len(conflicts)}")
    for c in conflicts:
        print("   ", c)
    total = sum(len(t["questions"]) for s in subjects for t in s["topics"])
    print("TOTAL questions:", total)


# --- Patches applied to the generated index.html -----------------------------
# The topic name (e.g. "ড. মুহম্মদ শহীদুল্লাহ") must not be visible while a
# test is running, nor in the results / review / history screens, otherwise
# students can tell which question bank a question came from. Topic selection
# on the setup screen keeps showing names (that is how you pick what to study).
PATCHES = [
    # session header subtitle: "টপিক: ..."
    (
        "        els.activeTopicsSubtitle.textContent = 'টপিক: ' + sess.topicNames.join(', ');",
        "        // Topic/source names stay hidden for the whole test + results.\n"
        "        els.activeTopicsSubtitle.textContent = '';\n"
        "        els.activeTopicsSubtitle.classList.add('hidden');",
    ),
    # per-question topic badge
    (
        "        els.currentTopicBadge.textContent = q.topicName;",
        "        els.currentTopicBadge.textContent = '';\n"
        "        els.currentTopicBadge.classList.add('hidden');",
    ),
    # results header caption: "বিষয় • টপিক: ..."
    (
        "        els.resultTopicsCaption.textContent =\n"
        "          res.subjectName + ' • টপিক: ' + res.topicNames.join(', ');",
        "        els.resultTopicsCaption.textContent = res.subjectName;",
    ),
    # topic-wise score breakdown on the results screen
    (
        '        <!-- Topic Breakdown -->\n'
        '        <div class="space-y-3">',
        '        <!-- Topic Breakdown (hidden: topic names would reveal the source) -->\n'
        '        <div class="space-y-3 hidden">',
    ),
    # per-question topic tag in the answer review
    (
        "          const tTag = document.createElement('span');\n"
        "          tTag.className = 'px-2.5 py-0.5 rounded-lg text-xs font-semibold bg-sky-100 dark:bg-sky-950 text-sky-800 dark:text-sky-200';\n"
        "          tTag.textContent = item.question.topicName;\n"
        "\n"
        "          leftMeta.appendChild(qNum);\n"
        "          leftMeta.appendChild(tTag);",
        "          leftMeta.appendChild(qNum);",
    ),
    # history entry title on the setup screen
    (
        "          title.textContent =\n"
        "            (item.mode === 'practice' ? '[প্র্যাকটিস] ' : '[পরীক্ষা] ') +\n"
        "            item.subjectName +\n"
        "            ' — ' +\n"
        "            (Array.isArray(item.topicNames) ? item.topicNames.join(', ') : '');",
        "          title.textContent =\n"
        "            (item.mode === 'practice' ? '[প্র্যাকটিস] ' : '[পরীক্ষা] ') +\n"
        "            item.subjectName;",
    ),
]


def apply_patches(text):
    for old, new in PATCHES:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"patch anchor matched {n} times (expected 1): {old[:70]!r}")
        text = text.replace(old, new)
    return text


def build_index_html(subjects):
    lines = open(SRC, encoding="utf-8").read().split("\n")
    assert lines[711].strip() == "const BCS_SUBJECTS = ["
    assert lines[1559].strip() == "];"
    head = lines[:710]  # up to the blank line after the qItem helper
    tail = lines[1560:]

    # locate the IIFE close: `    })();`
    iife_end = max(i for i, ln in enumerate(tail) if ln == "    })();")
    app_logic = tail[:iife_end]
    rest = tail[iife_end:]

    files = [f"data/{s['id']}.json" for s in subjects]
    files_js = ",\n".join(f"        '{f}'" for f in files)

    loader = f"""
      // Question data lives in data/*.json so this file stays small and the
      // site can be deployed as a plain static build (Vercel / Netlify / ...).
      let BCS_SUBJECTS = [];

      const SUBJECT_DATA_FILES = [
{files_js}
      ];

      async function loadSubjectData() {{
        const all = [];
        for (const file of SUBJECT_DATA_FILES) {{
          const res = await fetch(file);
          if (!res.ok) throw new Error(file + ' → HTTP ' + res.status);
          all.push.apply(all, await res.json());
        }}
        return all;
      }}

      // Everything below needs the data, so it runs once loading finished.
      function startApp() {{"""

    bootstrap = """      }

      loadSubjectData().then(function (subjects) {
        BCS_SUBJECTS = subjects;
        startApp();
      }).catch(function (err) {
        console.error(err);
        showErrorBanner('প্রশ্ন ডেটা লোড করা যায়নি: ' + (err && err.message ? err.message : err));
      });
"""

    out = head + loader.split("\n")[1:] + app_logic + bootstrap.split("\n") + rest

    # drop the trailing Netlify-only scripts (site is deployed on Vercel now)
    out = [ln for ln in out if "/.netlify/scripts/" not in ln]

    text = "\n".join(out)
    # refresh the hosting comment in <head>
    text = re.sub(
        r"<!-- This site is hosted on Netlify.*?-->",
        "<!-- Static site: index.html + data/*.json. Deploy as-is on Vercel. -->",
        text,
        flags=re.S,
    )
    text = apply_patches(text)

    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"\nindex.html written ({os.path.getsize(os.path.join(OUT, 'index.html'))} bytes)")


def write_aux_files():
    vercel = """{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "headers": [
    {
      "source": "/data/(.*)",
      "headers": [
        { "key": "Cache-Control", "value": "public, max-age=300, must-revalidate" }
      ]
    }
  ]
}
"""
    with open(os.path.join(OUT, "vercel.json"), "w", encoding="utf-8") as fh:
        fh.write(vercel)

    readme = """# এক্সাম ও প্র্যাকটিস পোর্টাল (Vercel-এ ডিপ্লয়ের জন্য)

`Bcs.html`-এর একই অ্যাপ, কিন্তু প্রশ্নের ডেটা আলাদা করে `data/*.json`-এ রাখা হয়েছে,
তাই `index.html` ছোট থাকে এবং স্ট্যাটিক হোস্টিংয়ে সরাসরি ডিপ্লয় করা যায়।

```
bcs-portal/
├── index.html      # অ্যাপের UI + লজিক (ডেটা ছাড়া)
├── data/
│   ├── bangla.json        # বাংলা ভাষা ও সাহিত্য (সব টপিক)
│   ├── math.json
│   ├── english.json
│   └── ... (মোট ১০টি ফাইল)
├── vercel.json
└── README.md
```

## লোকালি চালিয়ে দেখা

```bash
cd bcs-portal
python3 -m http.server 8000
# ব্রাউজারে: http://localhost:8000
```

> সরাসরি `index.html` ফাইলটি file:// দিয়ে খুললে কাজ করবে না — JSON লোড করতে
> একটি হোস্টার লাগবে (উপরের কমান্ডই যথেষ্ট)।

## Vercel-এ ডিপ্লয়

**পদ্ধতি ১ — CLI (দ্রুততম):**

```bash
cd bcs-portal
npx vercel          # প্রথমবার লগইন ও প্রজেক্ট তৈরি হবে
npx vercel --prod   # প্রোডাকশন ডিপ্লয়
```

**পদ্ধতি ২ — GitHub থেকে:**

1. `bcs-portal` ফোল্ডারটি একটি GitHub রিপোতে পুশ করুন।
2. [vercel.com/new](https://vercel.com/new) → রিপো সিলেক্ট করুন।
3. Framework preset: **Other**, Build Command: *(খালি)*, Output: *(খালি)*।
4. **Deploy** চাপুন — শেষ।

কোনো বিল্ড স্টেপ লাগবে না; Vercel স্ট্যাটিক ফাইলগুলোই সার্ভ করবে।

## ডেটা যোগ/আপডেট

- নতুন প্রশ্ন যোগ করতে হলে `data/<subject>.json` ফাইলে সংশ্ধান করুন —
  প্রতিটি ফাইল একটি সাবজেক্টের অ্যারে, ভেতরে `topics[] → questions[]`।
- প্রতিটি প্রশ্নের আকৃতি:

```json
{
  "id": "rt-226",
  "question": "প্রশ্নের লেখা...",
  "options": ["বিকল্প ১", "বিকল্প ২", "বিকল্প ৩", "বিকল্প ৪"],
  "correctIndex": 2,
  "examTag": "৩৫তম বিসিএস",
  "explanation": "সঠিক উত্তরের ব্যাখ্যা..."
}
```

- `correctIndex` ০-ভিত্তিক (প্রথম বিকল্প = 0)। অ্যাপ রান-টাইমে অপশন শাফল করে।
"""
    with open(os.path.join(OUT, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(readme)


if __name__ == "__main__":
    main()
