# AgriTrust: 3-minute demo script

Setup (once):
```
python -m app.agritrust.seed_demo
python scripts/make_demo_packets.py demo_packets      # verified.png, expired.png, unknown.png (synthetic)
```
Open `/#agritrust` on a phone-sized window.

1. **Problem (20s):** fake or expired seed, fertilizer and pesticide, and the farmer cannot tell from the pack.
2. **verified.png:** green "ডেটাবেসের সাথে মিলেছে", matched product card, "ডেমো ডেটা" badge, what to do next.
3. **expired.png:** red "মেয়াদ উত্তীর্ণ", advice "ব্যবহার করবেন না".
4. **unknown.png:** amber "ডেটাবেসে পাওয়া যায়নি" with the honest note that it is not proof of a fake.
5. **A blurry or dark photo:** grey "যাচাই করা যায়নি" with photo tips. Point out that we never show "low risk" when nothing could be read.
6. **Fix OCR by hand:** type the number in "পড়া তথ্য ঠিক করুন" and re-check. Or use "ছবি ছাড়াই যাচাই".
7. **Community:** "এই পণ্য নিয়ে অভিযোগ করুন" three times from different accounts, then Alerts tab: area signal appears, and
   the admin sees a drafted district alert to send.
8. **Honesty slide:** triage aid, not lab proof; data is only as good as the official import; measured on N real packets
   (`scripts/evaluate_agritrust.py`).
