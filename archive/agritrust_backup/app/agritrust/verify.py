"""AgriTrust verification logic (pure functions, no web framework).

Kept separate from the API so it can be unit-tested and evaluated offline.

Design rule: a scan that cannot be read is NOT "low risk". It is "unreadable", and no risk score is shown.
Verdicts: verified, matched_unverified, expired, not_found, suspicious, unreadable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from difflib import SequenceMatcher

_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
MIN_RELIABLE_CONFIDENCE = 0.55


def normalize_digits(text: str) -> str:
    return (text or "").translate(_BN_DIGITS)


def norm_key(value: str | None) -> str:
    """Alphanumeric uppercase key used to compare registration numbers regardless of spaces/dashes."""
    return re.sub(r"[^A-Z0-9]", "", normalize_digits(value or "").upper())


# ---------------------------------------------------------------- field extraction
_LABELLED_REG = re.compile(
    r"(?:reg(?:istration)?\.?\s*(?:no\.?|number|#)?|নিবন্ধন\s*(?:নং|নম্বর|নাম্বার)?|রেজি(?:ঃ|:)?\s*(?:নং)?)"
    r"\s*[:\-.]?\s*([A-Z0-9][A-Z0-9\-\/\.]{2,25})", re.I)
_AP_REG = re.compile(r"\bAP[\s\-–]?\d{2,6}\b", re.I)
_DATE = r"(\d{1,2}[\/\-\.]\d{2,4}|\d{4}[\/\-\.]\d{1,2}|\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4})"
_EXP = re.compile(r"(?:exp(?:iry)?(?:\s*date)?|use\s*before|best\s*before|মেয়াদ(?:\s*উত্তীর্ণ|\s*শেষ)?(?:\s*তারিখ)?)\s*[:\-.]?\s*" + _DATE, re.I)
_MFG = re.compile(r"(?:mfg(?:\.?\s*date)?|manufactured|manufacturing\s*date|production\s*date|উৎপাদন(?:\s*তারিখ)?)\s*[:\-.]?\s*" + _DATE, re.I)
_BATCH = re.compile(r"(?:batch|lot|ব্যাচ)\s*(?:no\.?|number|#|নং)?\s*[:\-.]?\s*([A-Z0-9][A-Z0-9\-\/]{2,29})", re.I)


def _best_fuzzy(text_l: str, candidates: list[str], cutoff: float = 0.86) -> list[str]:
    """Candidates (brand/manufacturer names from our DB) that appear in the OCR text, tolerating small OCR slips."""
    hits: list[tuple[float, str]] = []
    tokens = re.findall(r"[a-z0-9\u0980-\u09ff]+", text_l)
    for cand in {c for c in candidates if c and len(c) >= 3}:
        cl = cand.lower()
        if cl in text_l:
            hits.append((1.0, cand)); continue
        n = max(1, len(cl.split()))
        best = 0.0
        for i in range(len(tokens) - n + 1):
            window = " ".join(tokens[i:i + n])
            best = max(best, SequenceMatcher(None, cl, window).ratio())
        if best >= cutoff:
            hits.append((best, cand))
    hits.sort(key=lambda x: -x[0])
    return [c for _, c in hits[:5]]


def extract_fields(text: str, known_regs: list[str] | None = None, known_brands: list[str] | None = None,
                   known_makers: list[str] | None = None) -> dict:
    """Pull registration number, batch, dates and brand/manufacturer candidates from OCR text.

    known_* come from the local reference DB: a known registration number found anywhere in the text is the strongest signal.
    """
    compact = re.sub(r"\s+", " ", normalize_digits(text or "")).strip()
    reg = None
    reg_source = None
    key_text = norm_key(compact)
    for known in sorted(known_regs or [], key=len, reverse=True):
        k = norm_key(known)
        if len(k) >= 4 and k in key_text:
            reg, reg_source = known, "database_match"; break
    if reg is None:
        m = _LABELLED_REG.search(compact)
        if m and re.search(r"\d", m.group(1)):
            reg, reg_source = m.group(1).strip(".-/ ").upper(), "labelled"
        else:
            m = _AP_REG.search(compact)
            if m:
                reg, reg_source = re.sub(r"\s+", "", m.group(0)).upper(), "ap_pattern"
    batch = _BATCH.search(compact); exp = _EXP.search(compact); mfg = _MFG.search(compact)
    low = compact.lower()
    return {
        "registration_number": reg,
        "registration_source": reg_source,
        "batch_number": batch.group(1).strip().upper() if batch else None,
        "expiry_text": exp.group(1) if exp else None,
        "manufacture_date_text": mfg.group(1) if mfg else None,
        "brand_candidates": _best_fuzzy(low, known_brands or []),
        "manufacturer_candidates": _best_fuzzy(low, known_makers or []),
    }


def parse_date_text(value: str | None) -> date | None:
    value = normalize_digits(value or "").strip()
    if not value:
        return None
    value = value.replace(".", "/")
    for fmt in ("%m/%Y", "%m-%Y", "%m/%y", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%Y/%m", "%Y-%m", "%Y/%m/%d"):
        try:
            parsed = datetime.strptime(value, fmt).date()
        except ValueError:
            continue
        if fmt in ("%m/%Y", "%m-%Y", "%m/%y", "%Y/%m", "%Y-%m"):
            # month-only expiry means "valid through the end of that month"
            nxt = parsed.replace(year=parsed.year + (parsed.month == 12), month=1 if parsed.month == 12 else parsed.month + 1, day=1)
            return nxt.fromordinal(nxt.toordinal() - 1)
        return parsed
    return None


# ---------------------------------------------------------------- image quality
def assess_image_quality(path: str) -> dict:
    """Blur, brightness and size checks. Returns {ok, issues:[codes], tips_bn:[...], metrics:{...}}. Never raises."""
    out = {"ok": True, "issues": [], "tips_bn": [], "metrics": {}}
    try:
        import cv2
        import numpy as np
        img = cv2.imread(path)
        if img is None:
            return out
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        h, w = gray.shape
        blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        bright = float(np.mean(gray))
        contrast = float(np.std(gray))
        out["metrics"] = {"width": w, "height": h, "sharpness": round(blur, 1), "brightness": round(bright, 1), "contrast": round(contrast, 1)}
        if min(h, w) < 500:
            out["issues"].append("low_resolution"); out["tips_bn"].append("ছবির মাপ ছোট। প্যাকেটের আরও কাছ থেকে ছবি তুলুন।")
        if blur < 60:
            out["issues"].append("blurry"); out["tips_bn"].append("ছবি ঝাপসা। ফোন স্থির রেখে ফোকাস হওয়ার পর ছবি তুলুন।")
        if bright < 70:
            out["issues"].append("too_dark"); out["tips_bn"].append("ছবি অন্ধকার। আলোয় গিয়ে ছবি তুলুন।")
        elif bright > 215:
            out["issues"].append("too_bright"); out["tips_bn"].append("ছবিতে আলো বেশি বা ঝলক পড়েছে। সরাসরি রোদ বা ফ্ল্যাশ এড়িয়ে তুলুন।")
        if contrast < 28:
            out["issues"].append("low_contrast"); out["tips_bn"].append("লেখা ফিকে দেখাচ্ছে। লেবেল সমান আলোয় রেখে তুলুন।")
        out["ok"] = not out["issues"]
    except Exception:
        pass
    return out


def preprocess_variants(path: str, out_dir: str) -> list[str]:
    """Extra OCR inputs: upscaled+CLAHE grayscale and adaptive-threshold. Original is always tried first by the caller."""
    paths: list[str] = []
    try:
        import os
        import cv2
        img = cv2.imread(path)
        if img is None:
            return paths
        h, w = img.shape[:2]
        scale = 1600 / max(h, w)
        if scale > 1.0:
            img = cv2.resize(img, None, fx=min(scale, 2.5), fy=min(scale, 2.5), interpolation=cv2.INTER_CUBIC)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(gray)
        p1 = os.path.join(out_dir, "v_clahe.png"); cv2.imwrite(p1, clahe); paths.append(p1)
        den = cv2.fastNlMeansDenoising(clahe, None, 12, 7, 21)
        th = cv2.adaptiveThreshold(den, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11)
        p2 = os.path.join(out_dir, "v_thresh.png"); cv2.imwrite(p2, th); paths.append(p2)
    except Exception:
        pass
    return paths


# ---------------------------------------------------------------- verdict engine
@dataclass
class Verdict:
    verdict: str
    score: int | None
    level: str
    title_bn: str
    reasons_en: list[str] = field(default_factory=list)
    reasons_bn: list[str] = field(default_factory=list)
    limitations_en: list[str] = field(default_factory=list)
    limitations_bn: list[str] = field(default_factory=list)
    advice_bn: list[str] = field(default_factory=list)
    price_anomaly: bool = False


LIMIT_TRIAGE_EN = "This rules-based assessment is a triage aid, not a laboratory test, official certification or counterfeit determination."
LIMIT_TRIAGE_BN = "এটি নিয়মভিত্তিক সহায়ক যাচাই। ল্যাব পরীক্ষা, সরকারি সনদ বা নকল পণ্যের চূড়ান্ত প্রমাণ নয়।"


def judge(*, fields: dict, confidence: float | None, ocr_status: str, quality: dict | None,
          product_found: bool, product_verified: bool, product_name: str | None = None,
          product_is_demo: bool = False, match_basis: str | None = None,
          recent_reports: int = 0, price_anomaly: bool = False, today: date | None = None) -> Verdict:
    today = today or date.today()
    quality = quality or {"ok": True, "issues": [], "tips_bn": []}
    reg = fields.get("registration_number")
    reg_source = fields.get("registration_source")
    reg_strong = bool(reg) and (reg_source in ("database_match", "labelled", "manual") or (confidence or 0) >= MIN_RELIABLE_CONFIDENCE)
    expiry = parse_date_text(fields.get("expiry_text"))
    expired = bool(expiry and expiry < today)

    en: list[str] = []; bn: list[str] = []; lim_en: list[str] = []; lim_bn: list[str] = []; advice: list[str] = []
    score = 0

    if ocr_status in ("dependency_missing", "unavailable_or_failed") and not reg:
        return Verdict("unreadable", None, "unknown", "স্ক্যান করা যায়নি",
                       ["OCR engine was unavailable, so the package could not be read."],
                       ["লেখা পড়ার ইঞ্জিন এখন কাজ করছে না, তাই প্যাকেট পড়া যায়নি।"],
                       [LIMIT_TRIAGE_EN], [LIMIT_TRIAGE_BN],
                       ["নিচে নিবন্ধন নম্বর নিজে লিখে যাচাই করতে পারেন।"])

    if not reg or (not reg_strong and not product_found):
        why_en = "No registration number could be read reliably from the photo."
        why_bn = "ছবি থেকে নিবন্ধন নম্বর নির্ভরযোগ্যভাবে পড়া যায়নি।"
        tips = list(quality.get("tips_bn") or [])
        advice = tips + ["প্যাকেটের যে পাশে নিবন্ধন নম্বর ও মেয়াদ লেখা আছে সেই পাশের ছবি দিন।",
                         "না পারলে নিচের ঘরে নম্বরটি নিজে লিখে যাচাই করুন।"]
        if expired:
            return Verdict("expired", 100, "high", "মেয়াদ উত্তীর্ণ হতে পারে",
                           [why_en, f"The printed expiry ({fields.get('expiry_text')}) appears to be in the past."],
                           [why_bn, f"প্যাকেটের মেয়াদ ({fields.get('expiry_text')}) পার হয়ে গেছে বলে মনে হচ্ছে। নিজে চোখে মিলিয়ে নিন।"],
                           [LIMIT_TRIAGE_EN], [LIMIT_TRIAGE_BN], ["মেয়াদ পার হলে পণ্যটি ব্যবহার করবেন না, দোকানদারকে জানান।"])
        return Verdict("unreadable", None, "unknown", "যাচাই করা যায়নি",
                       [why_en], [why_bn], [LIMIT_TRIAGE_EN], [LIMIT_TRIAGE_BN], advice)

    # a registration number is available
    if product_found:
        if match_basis == "registration":
            en.append("Registration number matches a record in the local reference database.")
            bn.append("নিবন্ধন নম্বর স্থানীয় রেফারেন্স ডেটাবেসের একটি পণ্যের সাথে মিলেছে।")
        if product_is_demo:
            lim_en.append("The matched record is DEMO data, not an official register entry.")
            lim_bn.append("মিলে যাওয়া রেকর্ডটি ডেমো ডেটা, সরকারি নিবন্ধন নয়।")
        if not product_verified:
            score += 15
            lim_en.append("The matched database record is not marked verified.")
            lim_bn.append("মিলে যাওয়া রেকর্ডটি এখনো যাচাইকৃত চিহ্নিত নয়।")
    else:
        score += 25
        en.append("The registration number was read but is not in the current local reference database.")
        bn.append(f"নিবন্ধন নম্বর ({reg}) পড়া গেছে, কিন্তু স্থানীয় ডেটাবেসে পাওয়া যায়নি।")
        lim_en.append("The reference database may be incomplete or outdated; this is not proof of counterfeiting.")
        lim_bn.append("ডেটাবেস অসম্পূর্ণ বা পুরনো হতে পারে। এটি নকল হওয়ার প্রমাণ নয়।")
        advice.append("DAE-এর সরকারি তালিকায় নম্বরটি নিজে মিলিয়ে দেখুন বা উপজেলা কৃষি অফিসে জিজ্ঞেস করুন।")

    if expired:
        score += 40
        en.append(f"The printed expiry ({fields.get('expiry_text')}) appears to be in the past.")
        bn.append(f"প্যাকেটের মেয়াদ ({fields.get('expiry_text')}) পার হয়ে গেছে বলে মনে হচ্ছে। নিজে চোখে মিলিয়ে নিন।")
        advice.append("মেয়াদ পার হলে পণ্যটি ব্যবহার করবেন না।")
    elif fields.get("expiry_text") and expiry is None:
        score += 5
        en.append("Expiry text was detected but could not be interpreted.")
        bn.append("মেয়াদের লেখা পাওয়া গেছে কিন্তু তারিখ বোঝা যায়নি।")
    if not fields.get("expiry_text"):
        lim_en.append("No expiry date was read; check the printed date by eye.")
        lim_bn.append("মেয়াদ পড়া যায়নি। প্যাকেটে ছাপা তারিখ নিজে দেখুন।")
    if not fields.get("batch_number"):
        lim_bn.append("ব্যাচ নম্বর পড়া যায়নি।"); lim_en.append("Batch number was not read.")

    if confidence is not None and confidence < MIN_RELIABLE_CONFIDENCE and fields.get("registration_source") != "manual":
        score += 10
        en.append("OCR confidence is low; extracted fields may be inaccurate.")
        bn.append("লেখা পড়ার নির্ভরযোগ্যতা কম। বের করা তথ্য ভুল হতে পারে।")
    if quality.get("issues"):
        lim_bn.extend(quality.get("tips_bn") or [])

    if recent_reports >= 3:
        score += 25
        en.append(f"{recent_reports} farmer reports about this product were filed in the last 90 days.")
        bn.append(f"গত ৯০ দিনে এই পণ্য নিয়ে {normalize_bn(recent_reports)}টি কৃষকের অভিযোগ জমা পড়েছে।")
    elif recent_reports >= 1:
        score += 8
        en.append(f"{recent_reports} farmer report(s) about this product in the last 90 days.")
        bn.append(f"গত ৯০ দিনে এই পণ্য নিয়ে {normalize_bn(recent_reports)}টি অভিযোগ আছে।")
    if price_anomaly:
        score += 10
        en.append("The latest recorded price differs by more than 30% from comparable observations.")
        bn.append("সাম্প্রতিক দাম তুলনীয় দামের চেয়ে ৩০%-এর বেশি আলাদা।")
        lim_en.append("Pack size is not modelled separately; treat this as a review signal only.")
        lim_bn.append("প্যাকের মাপ আলাদা ধরা হয়নি; এটি শুধু পর্যালোচনার ইঙ্গিত।")

    score = min(score, 100)
    lim_en.append(LIMIT_TRIAGE_EN); lim_bn.append(LIMIT_TRIAGE_BN)
    uniq = lambda xs: list(dict.fromkeys(xs))

    if expired:
        verdict, title, level = "expired", "মেয়াদ উত্তীর্ণ হতে পারে", "high"
    elif product_found and product_verified and score < 20 and not recent_reports >= 3:
        verdict, title, level = "verified", "ডেটাবেসের সাথে মিলেছে", "low"
        advice.append("ব্যাচ নম্বর ও মেয়াদ প্যাকেটে নিজে মিলিয়ে নিন।")
    elif product_found and not product_verified and score < 45:
        verdict, title, level = "matched_unverified", "পাওয়া গেছে, তবে রেকর্ড যাচাইকৃত নয়", "moderate"
    elif not product_found and score < 45:
        verdict, title, level = "not_found", "ডেটাবেসে পাওয়া যায়নি", "moderate"
    else:
        verdict, title, level = "suspicious", "সন্দেহজনক — সতর্ক থাকুন", "high"
        advice.append("পণ্যটি কেনার বা ব্যবহারের আগে কৃষি অফিসে জানান; সন্দেহ হলে নিচে অভিযোগ করুন।")
    return Verdict(verdict, score, level, title, uniq(en), uniq(bn), uniq(lim_en), uniq(lim_bn), uniq(advice), price_anomaly)


def normalize_bn(n: int) -> str:
    return str(n).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
