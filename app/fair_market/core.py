
import os
import re
from pathlib import Path
from functools import lru_cache

from dotenv import load_dotenv


# ============================================================
# ENVIRONMENT CONFIGURATION
# ============================================================

# Project root: GrowthTwin-main/
ROOT_DIR = Path(__file__).resolve().parents[2]

# Load GrowthTwin main project's .env
load_dotenv(ROOT_DIR / ".env", override=False)


# ============================================================
# LLM CONFIGURATION
# ============================================================

# Supports both PROVIDER and legacy LLM_PROVIDER
PROVIDER = os.getenv(
    "PROVIDER",
    os.getenv("LLM_PROVIDER", "groq")
).lower()

GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "llama-3.3-70b-versatile"
)

MODEL = os.getenv(
    "ANTHROPIC_MODEL",
    "claude-sonnet-5-5"
)


# ============================================================
# FAIR MARKET CONFIGURATION
# ============================================================

FARM_SHARE = float(os.getenv("FAIR_FARM_SHARE", "0.7"))

TRANSPORT = float(
    os.getenv("TRANSPORT_TK_KG_KM", "0.01")
)

RAG_MIN_SIM = float(
    os.getenv("RAG_MIN_SIM", "0.78")
)

STALE_DAYS = int(
    os.getenv("STALE_DAYS", "90")
)

ROUTE_MAX_KM = float(
    os.getenv("ROUTE_MAX_KM", "200")
)


# ============================================================
# CROP NAME MAPPING
# ============================================================

CROPS = {
    # Specific names first
    "sweet potato": ["মিষ্টি আলু", "sweet potato"],
    "potato": ["আলু", "potato"],

    "onion": [
        "পেঁয়াজ", "পিয়াজ", "পেয়াজ",
        "onion", "piyaj"
    ],

    "tomato": ["টমেটো", "tomato"],

    "paddy": ["ধান", "paddy"],
    "rice": ["চাল", "rice"],

    "garlic": ["রসুন", "garlic"],

    "dried chilli": [
        "শুকনা মরিচ",
        "শুকনো মরিচ",
        "dried chili",
        "dried chilli",
        "dry chili",
        "dry chilli"
    ],

    "chilli": ["মরিচ", "chilli", "chili"],

    "brinjal": [
        "বেগুন",
        "brinjal",
        "eggplant"
    ],

    "lentil": ["মসুর", "lentil"],
    "ginger": ["আদা", "ginger"],
    "jute": ["পাট", "jute"],
    "banana": ["কলা", "banana"],
    "wheat": ["গম", "wheat"],

    "cabbage": ["বাঁধাকপি", "cabbage"],

    "cauliflower": [
        "ফুলকপি",
        "cauliflower"
    ],

    "pumpkin": ["কুমড়া", "pumpkin"],
    "cucumber": ["শসা", "cucumber"],
    "okra": ["ঢেঁড়স", "okra"],
}


# ============================================================
# CROP NORMALIZATION
# ============================================================

def norm_crop(s):
    s = (s or "").lower()

    for key, aliases in CROPS.items():
        if any(alias in s for alias in aliases):
            return key

    return None


def slug(t):
    return re.sub(
        r"[^a-z]+",
        " ",
        (t or "").lower()
    ).strip()


def crop_key(name):
    """
    Portal/dataset commodity name -> canonical crop key.
    Imported goods are kept separate.
    """

    n = (name or "").lower()

    k = norm_crop(n) or slug(n)

    if k and "imported" in n and not k.endswith(" imported"):
        return k + " imported"

    return k


# ============================================================
# SUPABASE CONNECTION
# ============================================================

@lru_cache
def sb():
    """
    Connect to GrowthTwin main Supabase database.
    """

    from supabase import create_client

    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_KEY")

    if not url:
        raise ValueError(
            "SUPABASE_URL missing. Check GrowthTwin root .env file."
        )

    if not key:
        raise ValueError(
            "SUPABASE_SERVICE_KEY missing. Check GrowthTwin root .env file."
        )

    return create_client(url, key)


# ============================================================
# LLM CLIENT
# ============================================================

@lru_cache
def llm():
    """
    Anthropic client.
    Only used when PROVIDER=anthropic.
    """

    import anthropic

    api_key = os.getenv("ANTHROPIC_API_KEY")

    if not api_key:
        raise ValueError(
            "ANTHROPIC_API_KEY missing from .env"
        )

    return anthropic.Anthropic(api_key=api_key)


# ============================================================
# EMBEDDING MODEL
# ============================================================

@lru_cache
def _embedder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(
        "intfloat/multilingual-e5-small"
    )


def embed(texts, kind="passage"):
    """
    Generate normalized multilingual embeddings.
    Supports Bangla and English.
    """

    return _embedder().encode(
        [f"{kind}: {t}" for t in texts],
        normalize_embeddings=True
    ).tolist()


# ============================================================
# CHAT FUNCTION
# ============================================================

def chat(system, user, max_tokens=600, json_mode=False):
    """
    Unified LLM interface.

    Supports:
    - Groq
    - Anthropic
    """

    # --------------------------------------------------------
    # ANTHROPIC
    # --------------------------------------------------------

    if PROVIDER == "anthropic":

        response = llm().messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[
                {
                    "role": "user",
                    "content": user
                }
            ]
        )

        return response.content[0].text

    # --------------------------------------------------------
    # GROQ
    # --------------------------------------------------------

    elif PROVIDER == "groq":

        import time
        import httpx

        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise ValueError(
                "GROQ_API_KEY missing from GrowthTwin .env"
            )

        body = {
            "model": GROQ_MODEL,
            "max_tokens": max_tokens,
            "temperature": 0.2,
            "messages": [
                {
                    "role": "system",
                    "content": system
                },
                {
                    "role": "user",
                    "content": user
                }
            ]
        }

        if json_mode:
            body["response_format"] = {
                "type": "json_object"
            }

        for attempt in range(3):

            response = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                json=body,
                timeout=60,
                headers={
                    "Authorization": f"Bearer {api_key}"
                }
            )

            if response.status_code == 429 and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue

            response.raise_for_status()

            return response.json()["choices"][0]["message"]["content"]

        raise RuntimeError(
            "Groq API request failed after 3 attempts."
        )

    else:
        raise ValueError(
            f"Unsupported LLM provider: {PROVIDER}. "
            "Use 'groq' or 'anthropic'."
        )


# ============================================================
# BANGLADESH DATE / TIME
# ============================================================

def today_bd():
    """
    Today's date in Bangladesh (UTC+6).
    Independent of server timezone.
    """

    from datetime import datetime, timedelta, timezone

    bd_timezone = timezone(
        timedelta(hours=6)
    )

    return datetime.now(
        bd_timezone
    ).date()
