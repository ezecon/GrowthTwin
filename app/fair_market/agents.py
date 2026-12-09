import json, math, pathlib, re, statistics as st
from datetime import date, timedelta
from typing import Optional, TypedDict
from langgraph.graph import StateGraph, END
from .core import sb, chat, embed, norm_crop, FARM_SHARE, TRANSPORT, RAG_MIN_SIM, STALE_DAYS, ROUTE_MAX_KM, CROPS, today_bd

try:
    import pathlib as _pl
    _DD = json.loads((_pl.Path(__file__).resolve().parents[1] / "data" / "moa_dropdowns.json").read_text(encoding="utf-8"))["data"]
    DIST_BN = {d["text_en"]: d["text_bn"] for d in _DD["districtList"]}
    MARKET_BN = {m["text_en"]: m["text_bn"] for m in _DD["marketList"]}
except Exception:
    DIST_BN, MARKET_BN = {}, {}

COORDS = {  # district HQ (lat, lon), approximate; includes common spelling variants
    "Bagerhat": (22.65, 89.78), "Bandarban": (22.20, 92.22), "Barguna": (22.15, 90.13), "Barisal": (22.70, 90.37),
    "Barishal": (22.70, 90.37), "Bhola": (22.69, 90.65), "Bogura": (24.85, 89.37), "Bogra": (24.85, 89.37),
    "Brahmanbaria": (23.96, 91.11), "Chandpur": (23.23, 90.65), "Chapainawabganj": (24.60, 88.28),
    "Chattogram": (22.36, 91.78), "Chittagong": (22.36, 91.78), "Chuadanga": (23.64, 88.85), "Comilla": (23.46, 91.18),
    "Cumilla": (23.46, 91.18), "Coxsbazar": (21.43, 92.01), "Cox": (21.43, 92.01), "Dhaka": (23.81, 90.41),
    "Dinajpur": (25.63, 88.64), "Faridpur": (23.60, 89.84), "Feni": (23.02, 91.40), "Gaibandha": (25.33, 89.53),
    "Gazipur": (24.00, 90.43), "Gopalganj": (23.01, 89.83), "Habiganj": (24.38, 91.42), "Jamalpur": (24.92, 89.94),
    "Jashore": (23.17, 89.21), "Jessore": (23.17, 89.21), "Jhalakathi": (22.64, 90.20), "Jhenaidah": (23.54, 89.17),
    "Joypurhat": (25.10, 89.02), "Khagrachhari": (23.12, 91.98), "Khulna": (22.85, 89.54), "Kishoreganj": (24.43, 90.78),
    "Kurigram": (25.81, 89.65), "Kushtia": (23.90, 89.12), "Lakshmipur": (22.94, 90.84), "Lalmonirhat": (25.99, 89.45),
    "Madaripur": (23.17, 90.20), "Magura": (23.49, 89.42), "Manikganj": (23.86, 90.00), "Meherpur": (23.76, 88.63),
    "Moulvibazar": (24.48, 91.77), "Munshiganj": (23.54, 90.53), "Mymensingh": (24.75, 90.40), "Naogaon": (24.80, 88.94),
    "Narail": (23.17, 89.50), "Narayanganj": (23.63, 90.50), "Narsingdi": (23.92, 90.72), "Natore": (24.41, 89.00),
    "Netrokona": (24.88, 90.73), "Nilphamari": (25.93, 88.86), "Noakhali": (22.87, 91.10), "Pabna": (24.00, 89.23),
    "Panchagarh": (26.34, 88.55), "Patuakhali": (22.36, 90.33), "Pirojpur": (22.58, 89.97), "Rajbari": (23.76, 89.64),
    "Rajshahi": (24.37, 88.60), "Rangamati": (22.73, 92.30), "Rangpur": (25.75, 89.25), "Satkhira": (22.72, 89.07),
    "Shariatpur": (23.22, 90.35), "Sherpur": (25.02, 90.02), "Sirajganj": (24.45, 89.70), "Sunamganj": (25.07, 91.40),
    "Sylhet": (24.90, 91.87), "Tangail": (24.25, 89.92), "Thakurgaon": (26.03, 88.47),
}

class S(TypedDict, total=False):
    question: str
    crop: Optional[str]
    offer: Optional[float]
    district: Optional[str]
    prices: dict
    fair: dict
    route: list
    docs: list
    facts: dict
    answer: str
    stop: bool
    mode: str
    bad: list
    retries: int
    offer_raw: Optional[float]
    offer_unit: Optional[str]
    unit_unclear: bool
    route_note: str
    local_market: dict
    places: list

# ---- agents -----------------------------------------------------------------
PARSE_SYS = (
    'You parse a Bangladeshi farmer\'s message (Bangla or romanized Bangla). Reply ONLY JSON: '
    '{"mode": "price" (price check / current price) | "market" (where or when to sell) | '
    '"rights" (law, rules, cheating, weighing fraud, license, complaint) | "other" (unrelated to crop prices, selling or '
    'marketing rights, e.g. weather, disease, greetings), '
    '"items": [{"crop": english crop name or null, "offer": number the middleman offered or null, '
    '"unit": "kg" | "maund" (মণ) | "quintal" (কুইন্টাল) | "other" (হালি, ডজন, পিস, বস্তা...) or null}] (max 3 crops), '
    '"district": english district name or null}. If the current message lacks a crop or district, take it from the previous questions. ধান = paddy (crop "paddy"), চাল = rice (crop "rice"). Example: "বগুড়ার কোন জায়গায় চিনির ভালো দাম পাব" -> mode market, crop sugar, district Bogura.')

UNIT_KG = {"kg": 1, "maund": 40, "quintal": 100}
UNIT_BN = {"kg": "কেজি", "maund": "মণ", "quintal": "কুইন্টাল"}

def parse_question(q, history=None):
    ctx = f"Previous questions: {history[-2:]}\n" if history else ""
    try:
        j = json.loads(re.sub(r"```(?:json)?", "", chat(PARSE_SYS, f"{ctx}Current: {q}", 300, json_mode=True)).strip("` \n"))
    except Exception:
        j = {}
    mode = j.get("mode") if j.get("mode") in ("price", "market", "rights", "other") else "price"
    items = []
    for it in (j.get("items") or [])[:3]:
        crop = norm_crop(it.get("crop")) or (it.get("crop") or "").strip().lower() or None
        unit = it.get("unit") or "kg"
        try:
            raw = float(it["offer"]) if it.get("offer") else None
        except (TypeError, ValueError):
            raw = None
        ok = raw is not None and unit in UNIT_KG
        items.append({"crop": crop, "offer": round(raw / UNIT_KG[unit], 1) if ok else None,
                      "raw": raw, "unit": unit, "unclear": raw is not None and not ok})
    if not items and mode in ("price", "market"):
        items = [{"crop": norm_crop(q), "offer": None, "raw": None, "unit": None, "unclear": False}]
    return {"mode": mode, "items": items, "district": j.get("district")}

def _like(crop):
    return "%" + re.sub(r"(oes|es|s)$", "", crop.lower()) + "%"

DAILY = {"moa-portal", "dam-daily", "field-survey"}
WINDOW = 20  # days; per price_type, counted back from that type's own latest date

def market_a(s: S):
    """Market Intelligence agent: SQL tool over structured prices."""
    if not s.get("crop"):
        return {"stop": True, "answer": "কোন ফসলের দাম জানতে চান? (যেমন: আলু, পেঁয়াজ, টমেটো)"}
    def _q(f):
        return f(sb().table("prices").select("*")).order("date", desc=True).limit(800).execute().data
    rows = _q(lambda t: t.eq("crop", s["crop"])) or _q(lambda t: t.ilike("crop", _like(s["crop"])))  # exact key first
    if not rows:
        return {"stop": True, "answer": "এই ফসলের দামের ডেটা এখনো ডাটাবেসে নেই।"}
    latest = {}
    for r in rows:
        latest[r["price_type"]] = max(latest.get(r["price_type"], r["date"]), r["date"])
    cut = {t: (date.fromisoformat(d) - timedelta(days=WINDOW)).isoformat() for t, d in latest.items()}
    rows = [r for r in rows if r["date"] > cut[r["price_type"]]]  # monthly data -> latest month only
    for t, d in latest.items():  # daily sources: use today's (latest) price only, not a multi-day mix
        if any(r["price_type"] == t and r["date"] == d and r.get("source") in DAILY for r in rows):
            rows = [r for r in rows if r["price_type"] != t or r["date"] == d]
    d = (s.get("district") or "").strip().lower()
    local = [r for r in rows if d and d in (r.get("district") or "").lower()]
    def groups(rs):
        g = {}
        for r in rs:
            g.setdefault(r["price_type"], []).append(float(r["price"]))
        return g
    nat, loc = groups(rows), groups(local)
    by_type, scope = {}, {}
    for t, v in nat.items():
        if len(loc.get(t, [])) >= 2:  # enough observations in the farmer's own district
            by_type[t], scope[t] = loc[t], "জেলার"
        else:
            by_type[t], scope[t] = v, "সারা দেশের"
    basis = "wholesale" if any(r["price_type"] == "wholesale" for r in rows) else "retail"
    by_dist = {}  # best-market comparison uses wholesale (what a seller can get) when available
    for r in rows:
        key = r.get("district") or r.get("market")
        if r["price_type"] == basis and key:
            m = by_dist.setdefault(key, {"p": [], "lat": r.get("lat"), "lon": r.get("lon")})
            m["p"].append(float(r["price"]))
    by_place = {}
    for r in local:
        if r["price_type"] == basis and r.get("market"):
            by_place.setdefault(r["market"], []).append(float(r["price"]))
    return {"prices": {
        "by_place": {k: {"price": round(st.median(v), 1), "n": len(v)} for k, v in by_place.items()},
        "as_of": max(latest.values()), "as_of_by_type": latest, "scope": scope, "route_basis": basis,
        "median": {k: round(st.median(v), 1) for k, v in by_type.items()},
        "n": {k: len(v) for k, v in by_type.items()},
        "by_market": {k: {"price": round(st.median(v["p"]), 1), "n": len(v["p"]), "lat": v["lat"], "lon": v["lon"]}
                      for k, v in by_dist.items()},
        "sources": sorted({r["source"] for r in rows if r.get("source")})[:3]}}

def fair_a(s: S):
    """Price Fairness agent: fair farm-gate price + middleman margin."""
    m = s["prices"]["median"]
    retail, whole = m.get("retail"), m.get("wholesale")
    farm = m.get("farm gate") or m.get("producer")  # WFP sometimes reports farm-level prices
    if s["crop"] not in CROPS:  # processed/non-farm goods (sugar, oil, salt...): no farm-gate price applies
        return {"fair": {"retail": retail, "wholesale": whole,
                         "note": "এটি কৃষকের সরাসরি উৎপাদিত পণ্য নয়, তাই ন্যায্য খামার-দাম হিসাব করা হয়নি; শুধু পাইকারি ও খুচরা দাম"}}
    fp = (sb().table("fair_prices").select("*").ilike("crop", _like(s["crop"])).eq("level", "producer")
          .order("date", desc=True).limit(1).execute().data)
    if fp:
        fair, basis = float(fp[0]["price"]), "সরকারি (DAM) নির্ধারিত উৎপাদক-মূল্য"
    elif farm:
        fair, basis = farm, "WFP-র কৃষক-পর্যায়ের (Farm Gate/Producer) দাম"
    elif whole:
        fair, basis = round(whole * FARM_SHARE, 1), f"আনুমানিক (পাইকারি দামের {int(FARM_SHARE * 100)}%)"
    elif retail:
        fair, basis = round(retail * 0.5, 1), "আনুমানিক (খুচরা দামের ৫০%)"
    else:
        return {"fair": {}}
    out = {"fair_farm_gate": fair, "basis": basis, "retail": retail, "wholesale": whole}
    o = s.get("offer")
    if o:
        out.update(offer=o,
                   verdict="অন্যায্য রকম কম" if o < fair * 0.85 else "কিছুটা কম" if o < fair else "ন্যায্য",
                   loss_per_kg=round(max(fair - o, 0), 1))
        if retail:
            out["middleman_margin_pct"] = round((retail - o) / retail * 100)
    return {"fair": out}

def _hav(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    h = (math.sin((p2 - p1) / 2) ** 2 +
         math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(h))

def _coord(name):
    return next((c for k, c in COORDS.items() if name and k.lower() in name.lower()), None)

def _route(s: S):
    """Route agent: is a farther market really better than the farmer's own district? (wholesale basis, net of transport)"""
    pr = s["prices"]
    bm, d, basis = pr["by_market"], s.get("district"), pr.get("route_basis", "retail")
    src = _coord(d) or next(((float(v["lat"]), float(v["lon"])) for k, v in bm.items()
                             if d and d.lower() in k.lower() and v["lat"] is not None), None)
    if not src:
        return {"route": [], "route_note": "", "local_market": {}}
    local, cands = None, []
    for k, v in bm.items():
        c = (float(v["lat"]), float(v["lon"])) if v["lat"] is not None else _coord(k)
        if not c or v.get("n", 2) < 2:  # skip thin samples
            continue
        km = _hav(src, c)
        net = v["price"] - km * TRANSPORT if basis == "wholesale" else v["price"] * FARM_SHARE - km * TRANSPORT
        item = {"market": k, "market_bn": DIST_BN.get(k, k), "price": v["price"],
                "price_basis": "পাইকারি" if basis == "wholesale" else "খুচরা", "km": round(km), "est_net_price": round(net, 1)}
        if d and d.lower() in k.lower():
            local = item
        elif km <= ROUTE_MAX_KM:  # farmers rarely haul further
            cands.append(item)
    cands.sort(key=lambda x: -x["est_net_price"])
    if local is None:
        return {"route": cands[:3], "local_market": {},
                "route_note": "আপনার জেলার যথেষ্ট ডেটা নেই, তাই লাভের তুলনা করা যায়নি"}
    for it in cands:
        it["gain_vs_local"] = round(it["est_net_price"] - local["est_net_price"], 1)
    need = max(1.0, 0.05 * local["est_net_price"])  # ignore differences that are just noise
    best = [x for x in cands[:3] if x["gain_vs_local"] >= need]
    return {"route": best, "local_market": local,
            "route_note": "" if best else "আপনার জেলার বাজারেই বেচা ভালো, দূরে গিয়ে উল্লেখযোগ্য লাভ নেই"}

def route_a(s: S):
    out = _route(s)
    pr = s["prices"]
    basis_bn = "পাইকারি" if pr.get("route_basis") == "wholesale" else "খুচরা"
    out["places"] = sorted(({"market": k, "market_bn": MARKET_BN.get(k, k), "price": v["price"], "price_basis": basis_bn}
                            for k, v in pr.get("by_place", {}).items()), key=lambda x: -x["price"])[:3]
    return out

def rag_a(s: S):
    """RAG agent: law/policy/supply-chain evidence from pgvector (rights questions + margin evidence)."""
    q = s["question"] if s.get("mode") == "rights" else f"{s['crop']} middleman margin supply chain intermediaries"
    try:
        r = sb().rpc("match_documents", {"query_embedding": embed([q], "query")[0],
                                         "match_count": 3}).execute().data
    except Exception:
        r = []
    return {"docs": [{"text": x["content"][:600], "source": x["source"]} for x in r if x["similarity"] >= RAG_MIN_SIM]}

def verify_a(s: S):
    """Verifier agent: freshness, sample-size and sanity checks; assemble grounded facts."""
    p = s["prices"]
    f = {"crop": s["crop"], "as_of": p["as_of"], "sources": p["sources"],
         "median_prices": p["median"], **s.get("fair", {}),
         "better_markets": s.get("route", []), "policy_notes": s.get("docs", []), "route_note": s.get("route_note", ""), "places_in_district": s.get("places", []), "local_market": s.get("local_market") or {}, "price_scope": "; ".join(f"{ {'retail': 'খুচরা', 'wholesale': 'পাইকারি'}.get(t, t)}: {v} দাম" for t, v in (p.get("scope") or {}).items())}
    warn = []
    if s.get("offer_raw"):
        f["offer_as_said"] = f"{s['offer_raw']:g} টাকা প্রতি {UNIT_BN.get(s.get('offer_unit'), s.get('offer_unit'))}"
    if s.get("unit_unclear"):
        warn.append("অফারের একক (কেজি/মণ) বুঝতে পারিনি, তাই যাচাই করা হয়নি")
    today = today_bd()
    age = (today - date.fromisoformat(p["as_of"])).days
    f["data_age_days"] = age
    if 0 < age <= 3 and today.weekday() in (4, 5):  # Friday / Saturday: the portal publishes nothing
        f["freshness_note"] = "শুক্র-শনিবার নতুন দাম প্রকাশিত হয় না; সর্বশেষ প্রকাশিত দামই দেখানো হলো"
    elif age > 20:  # monthly-style data
        f["freshness_note"] = "এটি মাসিক গড় দাম; আজকের হাটের দাম আলাদা হতে পারে"
    if age > STALE_DAYS:
        warn.append("ডেটা অনেক পুরনো, সর্বশেষ আপডেট হয়নি")
    d = [date.fromisoformat(x) for x in p["as_of_by_type"].values()]
    if len(d) > 1 and (max(d) - min(d)).days > 45:
        warn.append("খুচরা ও পাইকারি দামের তারিখে বড় ফারাক আছে")
    if any(n < 3 for n in p["n"].values()):
        warn.append("নমুনা কম, দাম আনুমানিক")
    if f.get("offer") and f.get("retail") and f["offer"] > f["retail"] * 1.5:
        warn.append("অফার খুচরা দামের চেয়ে অস্বাভাবিক বেশি; একক (কেজি/মণ) যাচাই করুন")
        f.pop("verdict", None)
    f["warnings"] = warn
    return {"facts": f}

RESP_SYS = ("তুমি 'দামসাথী', বাংলাদেশের কৃষকের দামের সহকারী। শুধু FACTS-এর সংখ্যা ব্যবহার করো; কোনো সংখ্যা বানাবে না। "
            "সহজ বাংলায় সর্বোচ্চ ৬ লাইন: (১) ন্যায্য দাম কত ও কীসের ভিত্তিতে (আনুমানিক হলে বলো), "
            "(২) অফার থাকলে প্রতি কেজিতে লস ও দালালের মার্জিন, (৩) ভালো বাজার থাকলে সেটা, "
            "(৪) দরদামের একটি বাক্য। শেষে ডেটার তারিখ ও সোর্স; freshness_note থাকলে সেটা বলো। price_scope বলো (জেলার দাম না সারা দেশের)। better_markets-এ জেলার নাম বাংলায় (market_bn) লেখো, লাভ (gain_vs_local) বলো; route_note থাকলে সেটাই বলো। places_in_district থাকলে জেলার ভেতরে কোন বাজারে (market_bn) কত দাম, বলো। fair_farm_gate না থাকলে শুধু পাইকারি-খুচরা দাম ও note বলো। warnings থাকলে জানাও।")

def respond_a(s: S):
    hint = (f"\nভুল ধরা পড়েছে: এই সংখ্যাগুলো FACTS-এ নেই: {s['bad']}। শুধু FACTS-এর সংখ্যা ব্যবহার করো।"
            if s.get("bad") else "")
    a = chat(RESP_SYS, f"প্রশ্ন: {s['question']}\nFACTS: {json.dumps(s['facts'], ensure_ascii=False)}{hint}")
    return {"answer": a, "retries": s.get("retries", 0) + (1 if s.get("bad") else 0)}

BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
def _nums(t):
    return re.findall(r"\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d)", "", t.translate(BN)))

def check_a(s: S):
    """Verifier (2nd pass): every number in the answer must exist in FACTS; retry once, else flag."""
    allowed = {float(x) for x in _nums(json.dumps(s["facts"], ensure_ascii=False))}
    bad = [x for x in _nums(s["answer"]) if float(x) > 10 and float(x) not in allowed]
    if bad and s.get("retries", 0) >= 1:
        return {"answer": s["answer"] + "\n⚠ কিছু সংখ্যা যাচাই করা যায়নি।", "bad": []}
    return {"bad": bad}

RIGHTS_SYS = ("তুমি 'দামসাথী'। শুধু DOCS-এর বক্তব্যের ভিত্তিতে সহজ বাংলায় সর্বোচ্চ ৫ লাইনে উত্তর দাও এবং কোন নথি (source) "
              "থেকে বলছ তা উল্লেখ করো। DOCS-এ উত্তর না থাকলে স্পষ্ট বলো 'নথিতে পাইনি' এবং স্থানীয় কৃষি বিপণন কর্মকর্তার (DAM) "
              "সাথে যোগাযোগ করতে বলো। শেষে এক লাইনে জানাও: এটি আইনি পরামর্শ নয়।")

def respond_rights(s: S):
    docs = s.get("docs") or []
    if not docs:
        return {"answer": "এই বিষয়ে আমার নথিতে উত্তর পাইনি। স্থানীয় কৃষি বিপণন কর্মকর্তার (DAM) সাথে যোগাযোগ করুন।",
                "facts": {"policy_notes": []}}
    a = chat(RIGHTS_SYS, f"প্রশ্ন: {s['question']}\nDOCS: {json.dumps(docs, ensure_ascii=False)}")
    return {"answer": a, "facts": {"policy_notes": docs}}

# ---- orchestrator (router + conditional edges) --------------------------------
g = StateGraph(S)
for name, fn in [("start_a", lambda s: {"retries": 0}), ("market_a", market_a), ("fair_a", fair_a),
                 ("route_a", route_a), ("rag_a", rag_a), ("verify_a", verify_a), ("respond_a", respond_a),
                 ("check_a", check_a), ("respond_rights", respond_rights)]:
    g.add_node(name, fn)
g.set_entry_point("start_a")
g.add_conditional_edges("start_a", lambda s: "rag_a" if s["mode"] == "rights" else "market_a")
g.add_conditional_edges("market_a", lambda s: END if s.get("stop") else "fair_a")
g.add_conditional_edges("fair_a", lambda s: "route_a" if (s["mode"] == "market" or s.get("district")) else "rag_a")
g.add_edge("route_a", "rag_a")
g.add_conditional_edges("rag_a", lambda s: "respond_rights" if s["mode"] == "rights" else "verify_a")
g.add_edge("verify_a", "respond_a")
g.add_edge("respond_a", "check_a")
g.add_conditional_edges("check_a", lambda s: "respond_a" if s.get("bad") else END)
g.add_edge("respond_rights", END)
graph = g.compile()

OFF_TOPIC = "আমি শুধু ফসলের দাম, কোথায় বেচবেন এবং কৃষি বিপণনের অধিকার নিয়ে সাহায্য করতে পারি।"

def answer(question, history=None):
    """Full pipeline: parse once, then run the agent graph once per crop (max 3)."""
    p = parse_question(question, history)
    if p["mode"] == "other":
        return [{"answer": OFF_TOPIC, "facts": {}, "crop": None, "offer": None}]
    runs = p["items"] if p["mode"] in ("price", "market") and p["items"] else [{}]
    out = []
    for it in runs:
        r = graph.invoke({"question": question, "mode": p["mode"], "crop": it.get("crop"),
                          "offer": it.get("offer"), "offer_raw": it.get("raw"), "offer_unit": it.get("unit"),
                          "unit_unclear": it.get("unclear", False), "district": p["district"],
                          "retries": 0, "bad": []})
        out.append({"answer": r["answer"], "facts": r.get("facts") or {}, "crop": r.get("crop"), "offer": r.get("offer")})
    return out
