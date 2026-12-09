"""Measure AgriTrust on a labelled set of real packet photos (for the thesis / paper).

    python scripts/evaluate_agritrust.py labels.csv --images ./packet_photos [--out report]

labels.csv columns (header required; leave a cell empty when the field is not printed):
    image, registration_number, batch_number, expiry_text, expected_verdict
expected_verdict is one of: verified, matched_unverified, expired, not_found, suspicious, unreadable

Reports field-level exact-match accuracy, verdict accuracy, a confusion matrix, and precision/recall for the
"needs attention" class (everything except verified). Writes <out>.json and <out>.md.
"""
import argparse
import csv
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

from app.agritrust import verify
from app.agritrust.advanced_platform import _run_ocr, _reference_lists
from app.agritrust.database import SessionLocal, init_db
from app.agritrust.models import Product, VerificationStatus

FIELDS = ["registration_number", "batch_number", "expiry_text"]


def norm(field, value):
    value = (value or "").strip()
    return verify.norm_key(value) if field in ("registration_number", "batch_number") else value.replace(".", "/").replace("-", "/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("labels"); ap.add_argument("--images", default="."); ap.add_argument("--out", default="agritrust_eval")
    a = ap.parse_args()
    init_db(); db = SessionLocal()
    regs, brands, makers = _reference_lists(db)
    rows = list(csv.DictReader(open(a.labels, encoding="utf-8-sig")))
    correct = {f: 0 for f in FIELDS}; present = {f: 0 for f in FIELDS}
    confusion: dict[str, Counter] = defaultdict(Counter); per_image = []; times = []
    for r in rows:
        path = str(Path(a.images) / r["image"])
        t0 = time.time()
        quality = verify.assess_image_quality(path)
        text, conf, engine, status = _run_ocr(path, regs)
        fields = verify.extract_fields(text, regs, brands, makers)
        times.append(time.time() - t0)
        product = None
        key = verify.norm_key(fields.get("registration_number"))
        if key:
            product = next((p for p in db.query(Product).all() if verify.norm_key(p.registration_number) == key), None)
        v = verify.judge(fields=fields, confidence=conf, ocr_status=status, quality=quality, product_found=bool(product),
                         product_verified=bool(product and product.status == VerificationStatus.verified),
                         product_is_demo=bool(product and product.is_demo), match_basis="registration" if product else None)
        for f in FIELDS:
            truth = norm(f, r.get(f))
            if truth:
                present[f] += 1
                correct[f] += int(norm(f, fields.get(f)) == truth)
        exp = (r.get("expected_verdict") or "").strip()
        if exp:
            confusion[exp][v.verdict] += 1
        per_image.append({"image": r["image"], "ocr_status": status, "confidence": conf, "predicted": v.verdict, "expected": exp,
                          "read": {f: fields.get(f) for f in FIELDS}})
    labelled = [p for p in per_image if p["expected"]]
    acc = sum(p["predicted"] == p["expected"] for p in labelled) / len(labelled) if labelled else None
    tp = sum(1 for p in labelled if p["expected"] != "verified" and p["predicted"] != "verified")
    fp = sum(1 for p in labelled if p["expected"] == "verified" and p["predicted"] != "verified")
    fn = sum(1 for p in labelled if p["expected"] != "verified" and p["predicted"] == "verified")
    unsafe = [p["image"] for p in labelled if p["expected"] != "verified" and p["predicted"] == "verified"]
    summary = {
        "images": len(rows), "avg_seconds_per_image": round(sum(times) / len(times), 2) if times else None,
        "field_accuracy": {f: (round(correct[f] / present[f], 3) if present[f] else None) for f in FIELDS},
        "verdict_accuracy": round(acc, 3) if acc is not None else None,
        "attention_precision": round(tp / (tp + fp), 3) if tp + fp else None,
        "attention_recall": round(tp / (tp + fn), 3) if tp + fn else None,
        "unsafe_verified_images": unsafe,   # expected a warning but the system said "verified": the costliest error
        "confusion": {k: dict(v) for k, v in confusion.items()}, "per_image": per_image,
    }
    Path(a.out + ".json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [f"# AgriTrust evaluation ({len(rows)} images)", "",
          f"- Verdict accuracy: {summary['verdict_accuracy']}", f"- Attention precision / recall: {summary['attention_precision']} / {summary['attention_recall']}",
          f"- Field accuracy: {summary['field_accuracy']}", f"- Avg seconds per image: {summary['avg_seconds_per_image']}",
          f"- Unsafe 'verified' images: {unsafe or 'none'}", "", "## Confusion (expected -> predicted)"]
    for k, v in confusion.items():
        md.append(f"- {k}: {dict(v)}")
    Path(a.out + ".md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
