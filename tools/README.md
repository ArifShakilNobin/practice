# PDF থেকে প্রশ্ন নিষ্কাশন ও সাইট বিল্ড টুল

এই ফোল্ডারের কোড দিয়ে মূল সাইটটি তৈরি হয়েছে। এখানে কোনো প্রশ্ন যোগ করতে হলে
এই টুলগুলোই ব্যবহার করবেন। **ডিপ্লয়ে অংশ নেয় না** — রিপোর রুটের `index.html` ও
`data/*.json` থেকেই Vercel সাইট তৈরি হয় (`.vercelignore`-এ `tools/` বাদ দেওয়া আছে)।

## ফাইল

| ফাইল | কাজ |
|---|---|
| `extract.py` | PDF → প্রশ্ন JSON। poppler (`pdftotext`, `pdftohtml`, `pdftoppm`) ব্যবহার করে |
| `build_site.py` | প্রশ্ন JSON + `Bcs.html` → `index.html` + `data/*.json` |
| `out__<বিষয়>.json` | ১১টি PDF/উৎস থেকে নিষ্কাশিত ১৫৯৫টি প্রশ্ন (কাঁচা ফলাফল) |
| `fixup.py` | ত্রিভুজ PDF-এর ভিজ্যুয়াল যাচাইকরণে পাওয়া ত্রুটির সংশোধন (সেই out ফাইলের উপর চালান) |
| `fixup_eng.py` | English literature PDF-এর যাচাইকরণে পাওয়া ত্রুটির সংশোধন (Q357: উৎসে bold নেই, ব্যাখ্যা থেকে উত্তর ঠিক করা) |
| `bcs-html-data.json` | মূল `Bcs.html`-এর ডেটা (JSON-এ রূপান্তরিত) |

## নতুন PDF যোগের ধাপ

```bash
# ১. প্রথমে poppler-utils লাগবে
sudo apt install poppler-utils

# ২. নিষ্কাশন — ফলাফল হবে out__<নাম>.json
python3 extract.py "<PDF ফাইলের নাম (এক্সটেনশন ছাড়া)>"

# ৩. সাইট বিল্ড — index.html + data/*.json তৈরি হবে
python3 build_site.py
```

### `extract.py` চালানোর আগে যা ঠিক করতে হবে

- PDF ফাইলগুলো যে ডিরেক্টরিতে রাখা আছে সেখানে `cd` করে চালান (স্ক্রিপ্ট সেই
  ডিরেক্টরিতে `out__*.json` লেখে)।
- যদি PDF-এর নাম বদলায়, তাহলে `build_site.py`-এর `PDF_TOPIC` ম্যাপে নতুন নাম যোগ
  করতে হবে (সেটি PDF নাম → সাইটের topic id)।
- নতুন টপিক লাগলে `build_site.py`-এর `NEW_TOPICS`-এ যোগ করুন — `subject` কী দিয়ে
  সাবজেক্ট নির্দিষ্ট করা যায় (ডিফল্ট `bangla`; যেমন `ত্রিভুজ` → `math`)।
- নিষ্কাশনের পর ফলাফল চোখে দিয়ে যাচাই করুন — কোনো ত্রুটি পেলে সরাসরি out
  ফাইলে সংশোধন করুন (ত্রিভুজ PDF-এর ক্ষেত্রে `fixup.py` এভাবেই তৈরি হয়েছে)।

### `build_site.py` চালানোর আগে যা ঠিক করতে হবে

দুটি পাথ লাগবে — স্ক্রিপ্ট ডিফল্টে নিচেরগুলো ধরে নেয়, চাইলে এনভায়রনমেন্ট
ভ্যারিয়েবল দিয়েও বদলানো যায়:

```bash
export BCS_SRC=/path/to/Bcs.html      # মূল এক-ফাইল অ্যাপ (অপরিবর্তিত থাকবে)
export BCS_OUT=/path/to/bcs-portal    # যেখানে index.html + data/ লেখা হবে
python3 build_site.py
```

ডিফল্ট মান: `SRC=/home/nobin/Project/Bcs.html`, `OUT=/home/nobin/Project/bcs-portal`।

সাথে `Bcs.html`-এর ডেটা লাগবে — এই ফোল্ডারে `bcs-html-data.json` আছেই (পুরনো
ডেটা; `site/existing.json` থাকলে সেটাই অগ্রাধিকার পায়)। `Bcs.html` বদলালে নিচের
কমান্ড দিয়ে নতুন করে তৈরি করুন (ডেটা ব্লকটা JavaScript, তাই Python নয়, node লাগবে):

```bash
node -e "
const fs=require('fs');
const lines=fs.readFileSync('/home/nobin/Project/Bcs.html','utf8').split('\n');
const block=lines.slice(711,1560).join('\n');   // const BCS_SUBJECTS = [ ... ];
function qItem(id,question,options,correctIndex,examTag,explanation){
  return {id,question,options,correctIndex,examTag:examTag||'',explanation:explanation||''};
}
let BCS_SUBJECTS;
eval(block.replace('const BCS_SUBJECTS','BCS_SUBJECTS'));
fs.writeFileSync('bcs-html-data.json', JSON.stringify(BCS_SUBJECTS,null,1));
console.log('subjects', BCS_SUBJECTS.length);
"
```

> মনে রাখবেন: `build_site.py` প্রতিবার `Bcs.html` থেকে শুরু করে নতুন করে বিল্ড করে,
> তাই এটি idempotent — একাধিকবার চালালেও একই ফলাফল পাওয়া যায়।

## গুরুত্বপূর্ণ টিপস

- **সঠিক উত্তর** PDF-এ **bold** হয়ে থাকে — স্ক্রিপ্ট সেটিই শনাক্ত করে।
- English literature PDF-এ অপশন দুই-কলামে টেবিল-আকারে সাজানো, তাই অপশন-পার্সিং
  **ব্যান্ড-সেগমেন্টেশন** করে: ৬০০ dpi রেন্ডারে কালি-ব্যবধান মেপে সেল-ভেতরের লাইনগ্যাপ
  (~১২.৭–১৩.৫ pt) আর সেল-সীমার গ্যাপ (≥১৫.৭ pt) আলাদা করা হয় (`CELL_GAP`)।
  প্রশ্নের উত্তর-নির্দেশক সারি (যেমন `ঙ খ ও ঘ`) ক্যাননিকাল ক-খ-গ-ঘ ক্রম থেকে সরে গেলে
  সেটি `INDICATOR` ফ্ল্যাগ হিসেবে চিহ্নিত হয়, তার অ-ঙ অক্ষরগুলোই সঠিক উত্তর ধরা হয়
  (বোল্ড-স্প্যানের চেয়ে অগ্রাধিকার)। উৎসে bold না থাকলে `NO-BOLD` ফ্ল্যাগ পড়ে —
  সেক্ষেত্রে ব্যাখ্যা দেখে `fixup_eng.py`-এর মতো fixup ফাইলে উত্তর ঠিক করুন।
  ফ্ল্যাগ পাওয়া গেলে out ফাইলে `_flag` কী থাকে (সাইটে যায় না), বিল্ডের আগে চোখে
  দিয়ে যাচাই করুন।
- চতুর্ভুজ PDF-এ সঠিক উত্তর **সবুজ রঙে** হাইলাইট করা ছিল (bold নয়), তাই সেই প্রশ্নগুলো
  উৎস পেজের MathML `masterQuestions` থেকে রূপান্তর করে `out__চতুর্ভুজ.json` তৈরি করা হয়েছে।
- কিছু PDF-এ গ্লিফ ছুঁয়ে যাওয়ায় poppler ভুল জায়গায় space দেয় (যেমন `ফু টে` →
  আসলে `ফুটে`)। `extract.py` ৬০০ dpi রেন্ডার করে আসল কালি-ব্যবধান মেপে সেটি সংশোধন
  করে (`JOIN_GAP_PT`)। নতুন PDF-এ ফলাফল চোখে দিয়ে যাচাই করে নিন।
- প্রশ্নের সাথে পরীক্ষার ট্যাগ (`৪৫তম বিসিএস`) ও ব্যাখ্যা আলাদা করা হয় অনুভূমিক
  ব্যবধান দেখে; পেজের প্রমোশন ব্লক ও পৃষ্ঠা নম্বর বাদ ফেলা হয়।
- বিল্ডের পর `data/*.json` যাচাই: প্রতিটি প্রশ্নে ৪–৫টি অপশন, `correctIndex` সীমার
  মধ্যে, প্রশ্ন ও ব্যাখ্যা খালি নয়, কোনো দুইটি প্রশ্নের id এক নয়।
