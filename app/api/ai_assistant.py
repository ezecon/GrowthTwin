"""General GrowthTwin AI assistant: text + optional image, Groq vision/chat + optional RAG."""
import logging
import base64
import os
import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, Request
from ..core.auth import User, current_user
from ..core.config import get_settings
from ..services import rag, llm
from ..services.ai_project_context import build_farmer_context
from .auth import _limit

log=logging.getLogger("growthtwin.ai")
router = APIRouter(prefix="/ai", tags=["AI assistant"])
MAX_IMAGE = 5 * 1024 * 1024
ALLOWED = {"image/jpeg", "image/png", "image/webp"}

@router.post("/chat")
async def chat(request: Request, prompt: str = Form("", max_length=4000), use_rag: bool = Form(True),
               image: UploadFile | None = File(None), user: User = Depends(current_user)):
    _limit(request, "ai-chat", 15)
    prompt = prompt.strip()
    if not prompt and not image:
        raise HTTPException(422, "প্রশ্ন লিখুন অথবা একটি ছবি দিন।")
    if image and image.content_type not in ALLOWED:
        raise HTTPException(415, "শুধু JPG, PNG বা WEBP ছবি দেওয়া যাবে।")
    image_bytes = await image.read() if image else b""
    if image_bytes:
        try:  # Groq rejects very large base64 images: downscale to <=1280px JPEG
            from io import BytesIO
            from PIL import Image, ImageOps
            im = ImageOps.exif_transpose(Image.open(BytesIO(image_bytes))).convert("RGB"); im.thumbnail((1280, 1280))
            buf = BytesIO(); im.save(buf, "JPEG", quality=85); image_bytes = buf.getvalue(); image.content_type = "image/jpeg"
        except Exception:
            pass
    if len(image_bytes) > MAX_IMAGE:
        raise HTTPException(413, "ছবির সর্বোচ্চ আকার ৫ MB।")
    evidence = await rag.retrieve(prompt, k=6) if use_rag and prompt else []
    context = "\n".join(f"[{x['source']}, page {x.get('page')}] {x['snippet']}" for x in evidence)
    project_context = await build_farmer_context(user)
    system = ("You are GrowthTwin's bilingual agriculture and general-purpose assistant and know the GrowthTwin product documentation. "
              "Answer the user's question in the language they use. Be accurate, concise and transparent. "
              "For agricultural diagnosis from an image, describe visible symptoms, give possible causes rather than certainty, "
              "ask for crop/location/age if needed, and recommend local expert confirmation for pesticide dosage. "
              "Never invent facts or claim an image proves a disease. "
              "Use project documentation and live Supabase facts when relevant. Clearly distinguish platform documentation, this authenticated farmer's own records, public market data, and general knowledge. "
              "Only use the private records included below; never infer or reveal another user's data. Preserve real versus simulation labels and dates. If a table is unavailable or empty, say so instead of guessing. " +
              ("\nRETRIEVED GROW THTWIN / AGRICULTURE RAG REFERENCES:\n" + context if context else "\nNo matching Supabase RAG references were retrieved for this query.") +
              "\nLIVE SUPABASE CONTEXT FOR THE AUTHENTICATED USER:\n" + project_context)
    user_content = [{"type":"text", "text":prompt or "ছবিটি দেখে কী বোঝা যাচ্ছে?"}]
    if image_bytes:
        b64=base64.b64encode(image_bytes).decode("ascii")
        user_content.append({"type":"image_url", "image_url":{"url":f"data:{image.content_type};base64,{b64}"}})
    messages=[{"role":"system","content":system}, {"role":"user","content":user_content if image_bytes else (prompt or "ছবিটি দেখে কী বোঝা যাচ্ছে?")}]
    settings=get_settings(); key=settings.groq_api_key or os.getenv("GROQ_API_KEY", "")
    model=(settings.groq_vision_model if image_bytes else settings.groq_model) or os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
    if key:
        models=[model]
        if image_bytes:
            models += [m.strip() for m in os.getenv("GROQ_VISION_FALLBACKS","").split(",") if m.strip()]
            # Qwen 3.8 27B is Groq's currently documented multimodal model.
            models.append("qwen/qwen3.8-27b")
        models=list(dict.fromkeys(models))
        last=""
        for model in models:
            try:
                async with httpx.AsyncClient(timeout=settings.llm_timeout_s) as client:
                    res=await client.post(settings.groq_base_url.rstrip("/")+"/chat/completions",
                        headers={"Authorization":f"Bearer {key}"},
                        json={"model":model,"messages":messages,"temperature":0.25,"max_tokens":1200})
                if res.status_code>=400:
                    try: last=res.json().get("error",{}).get("message","") or res.text[:300]
                    except Exception: last=res.text[:300]
                    log.warning("Groq %s error with model %s: %s", res.status_code, model, last)
                    last=f"HTTP {res.status_code} (model {model}): {last}"; continue
                answer=res.json()["choices"][0]["message"]["content"]; last=""; break
            except Exception as exc:
                log.warning("Groq call failed with model %s: %r", model, exc); last=f"{type(exc).__name__}: {exc}"
        if last:
            raise HTTPException(502, f"AI সেবা থেকে উত্তর পাওয়া যায়নি — {last}")
    elif not image_bytes:
        answer=await llm.chat(messages, max_tokens=1200)
        if not answer: raise HTTPException(503, "AI চালু করতে GROQ_API_KEY অথবা XAI_API_KEY কনফিগার করুন।")
    else:
        raise HTTPException(503, "ছবিসহ AI ব্যবহারের জন্য GROQ_API_KEY কনফিগার করুন।")
    return {"answer":answer,"provider":"groq" if key else "xai","model":model if key else settings.grok_model,
            "rag_used":bool(evidence),"sources":evidence}
