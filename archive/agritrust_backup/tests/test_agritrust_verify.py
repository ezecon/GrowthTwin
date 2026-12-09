"""Unit tests for AgriTrust verification logic (no database or web framework needed)."""
from datetime import date

from app.agritrust import verify

TODAY = date(2026, 11, 29)


def judge(**kw):
    base = dict(fields={}, confidence=0.9, ocr_status="completed", quality=None, product_found=False,
                product_verified=False, today=TODAY)
    base.update(kw)
    return verify.judge(**base)


def test_bangla_digits_and_labelled_fields():
    f = verify.extract_fields("নিবন্ধন নং: ১২৩৪ ব্যাচ নং B২২০৩ মেয়াদ ০৩/২০২৫")
    assert f["registration_number"] == "1234" and f["batch_number"] == "B2203" and f["expiry_text"] == "03/2025"


def test_known_registration_found_in_noisy_text():
    f = verify.extract_fields("xx R E G AP - 4471 yy", known_regs=["AP-4471"])
    assert f["registration_number"] == "AP-4471" and f["registration_source"] == "database_match"


def test_brand_fuzzy_match_tolerates_ocr_slip():
    f = verify.extract_fields("brand neemguard ltd", known_brands=["NeemGuarb", "Other"], known_makers=[])
    assert f["brand_candidates"] == ["NeemGuarb"]


def test_month_only_expiry_is_end_of_month():
    assert verify.parse_date_text("03/2025") == date(2025, 3, 31)
    assert verify.parse_date_text("১২/২০২৬") == date(2026, 12, 31)
    assert verify.parse_date_text("garbage") is None


def test_unreadable_scan_has_no_score_and_is_never_low_risk():
    v = judge(fields={"registration_number": None}, confidence=0.3,
              quality={"ok": False, "issues": ["blurry"], "tips_bn": ["ঝাপসা"]})
    assert v.verdict == "unreadable" and v.score is None and v.level == "unknown" and v.advice_bn


def test_weak_ap_pattern_with_low_confidence_is_unreadable_not_not_found():
    v = judge(fields={"registration_number": "AP-77", "registration_source": "ap_pattern"}, confidence=0.3)
    assert v.verdict == "unreadable"


def test_verified_product():
    v = judge(fields={"registration_number": "AP-1", "registration_source": "database_match", "expiry_text": "12/2027"},
              product_found=True, product_verified=True, match_basis="registration")
    assert v.verdict == "verified" and v.level == "low"


def test_expired_overrides_verified():
    v = judge(fields={"registration_number": "AP-1", "registration_source": "database_match", "expiry_text": "03/2025"},
              product_found=True, product_verified=True, match_basis="registration")
    assert v.verdict == "expired" and v.level == "high"


def test_expired_visible_even_when_number_unreadable():
    v = judge(fields={"registration_number": None, "expiry_text": "03/2025"}, confidence=0.3)
    assert v.verdict == "expired"


def test_unknown_number_is_not_found_with_caution():
    v = judge(fields={"registration_number": "AP-9999", "registration_source": "labelled"})
    assert v.verdict == "not_found" and any("প্রমাণ নয়" in x for x in v.limitations_bn)


def test_matched_but_unverified_record():
    v = judge(fields={"registration_number": "AP-1", "registration_source": "database_match"},
              product_found=True, product_verified=False, match_basis="registration")
    assert v.verdict == "matched_unverified"


def test_many_recent_reports_turn_verified_into_suspicious():
    v = judge(fields={"registration_number": "AP-1", "registration_source": "database_match"},
              product_found=True, product_verified=True, match_basis="registration", recent_reports=4)
    assert v.verdict == "suspicious"


def test_demo_record_is_disclosed():
    v = judge(fields={"registration_number": "DEMO-AP-1", "registration_source": "database_match"},
              product_found=True, product_verified=True, product_is_demo=True, match_basis="registration")
    assert any("ডেমো" in x for x in v.limitations_bn)


def test_ocr_engine_missing_gives_clear_message():
    v = judge(fields={"registration_number": None}, confidence=None, ocr_status="dependency_missing")
    assert v.verdict == "unreadable" and "নিজে লিখে" in v.advice_bn[0]
