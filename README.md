# এক্সাম ও প্র্যাকটিস পোর্টাল (Vercel-এ ডিপ্লয়ের জন্য)

`Bcs.html`-এর একই অ্যাপ, কিন্তু প্রশ্নের ডেটা আলাদা করে `data/*.json`-এ রাখা হয়েছে,
তাই `index.html` ছোট থাকে এবং স্ট্যাটিক হোস্টিংয়ে সরাসরি ডিপ্লয় করা যায়।

```
practice/
├── index.html      # অ্যাপের UI + লজিক (ডেটা ছাড়া)
├── data/
│   ├── bangla.json        # বাংলা ভাষা ও সাহিত্য (সব টপিক)
│   ├── math.json
│   ├── english.json
│   └── ... (মোট ১০টি ফাইল)
├── tools/          # PDF নিষ্কাশন ও বিল্ড স্ক্রিপ্ট (ডিপ্লয়ে যায় না)
├── vercel.json
├── .vercelignore
└── README.md
```

## লোকালি চালিয়ে দেখা

```bash
git clone https://github.com/ArifShakilNobin/practice.git
cd practice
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

## PDF থেকে প্রশ্ন যোগ করার টুল

`tools/` ফোল্ডারে মূল নিষ্কাশন স্ক্রিপ্ট ও PDF-এর কাঁচা
ফলাফল রাখা আছে — `tools/extract.py` (PDF → প্রশ্ন JSON) ও `tools/build_site.py`
(JSON → `data/*.json` + `index.html`)। নতুন PDF যোগ করার ধাপ `tools/README.md`-তে
বিস্তারিত লেখা আছে। (এই `tools/` ফোল্ডার শুধু সোর্স — Vercel সাইটে যায় না,
`.vercelignore` দেখুন।)
