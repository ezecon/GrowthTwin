"""WhatsApp + SMS endpoints.

  POST   /messaging/link-request       (logged in) send OTP to account phone
  POST   /messaging/link-verify        (logged in) verify OTP and link WhatsApp
  GET    /messaging/status             (logged in) is a phone linked, are alerts on
  DELETE /messaging/link               (logged in) unlink the phone
  GET    /messaging/whatsapp/webhook   Meta webhook verification
  POST   /messaging/whatsapp/webhook   incoming WhatsApp messages (text + photos); signature-checked
  SMS is outbound Plot Twin alert delivery only; no interactive inbound SMS advisor
"""
import hmac
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from ..core.auth import User, current_user
from ..core.channel_store import CODE_TTL_S, get_channel_store
from ..core.config import get_settings
from ..services import channels, chat_flow, notify
from .auth import _limit

log = logging.getLogger("growthtwin.messaging")
router = APIRouter(prefix="/messaging", tags=["messaging"])


# ------------------------------------------------------------------ account side (logged-in farmer)
@router.post("/link-request")
async def request_whatsapp_link(request: Request, user: User = Depends(current_user)):
    """Send an OTP to the phone number saved on this signed-in account."""
    _limit(request, "linkrequest", 5)
    phone = channels.normalize_phone(user.phone)
    if not phone:
        raise HTTPException(400, "আপনার অ্যাকাউন্টে সঠিক বাংলাদেশি মোবাইল নম্বর যোগ করুন।")
    code = await get_channel_store().create_code(user.id)
    status = await channels.wa_send_text(phone, f"GrowthTwin WhatsApp verification code: {code}. এটি কাউকে দেবেন না। ১০ মিনিটের মধ্যে GrowthTwin অ্যাপে লিখুন।")
    if status == "failed":
        raise HTTPException(502, "WhatsApp-এ verification code পাঠানো যায়নি। প্রথমে GrowthTwin Business নম্বরে একটি message পাঠিয়ে আবার চেষ্টা করুন।")
    return {"sent": status == "sent", "simulated": status == "simulated",
            "phone_masked": notify.mask(phone), "expires_in_s": CODE_TTL_S,
            "message_bn": "WhatsApp-এ পাঠানো কোডটি এই অ্যাপে লিখে যাচাই করুন।"}

class LinkVerifyIn(BaseModel):
    code: str = Field(..., pattern=r"^\d{6}$")

@router.post("/link-verify")
async def verify_whatsapp_link(body: LinkVerifyIn, user: User = Depends(current_user)):
    phone = channels.normalize_phone(user.phone)
    if not phone:
        raise HTTPException(400, "অ্যাকাউন্টের মোবাইল নম্বর পাওয়া যায়নি।")
    verified = await get_channel_store().consume_code_for_user(body.code, user.id)
    if not verified:
        raise HTTPException(400, "কোডটি সঠিক নয়, অন্য অ্যাকাউন্টের অথবা মেয়াদ শেষ।")
    store = get_channel_store()
    old = await store.get_link_by_user(user.id)
    if old and old["phone"] != phone:
        await store.delete_link(old["phone"])
    rec = await store.get_link(phone) or chat_flow.new_rec(phone)
    rec.update(user_id=user.id, session_id=None, queue=[], answers={})
    await store.save_link(rec)
    return {"linked": True, "phone_masked": notify.mask(phone),
            "message_bn": "আপনার যাচাইকৃত WhatsApp নম্বর GrowthTwin অ্যাকাউন্টের সঙ্গে যুক্ত হয়েছে।"}

@router.get("/status")
async def status(user: User = Depends(current_user)):
    rec = await get_channel_store().get_link_by_user(user.id)
    return {"linked": bool(rec), "phone_masked": notify.mask(rec["phone"]) if rec else "",
            "alerts": bool(rec and rec.get("alerts"))}


@router.delete("/link")
async def unlink(user: User = Depends(current_user)):
    store = get_channel_store()
    rec = await store.get_link_by_user(user.id)
    if rec:
        await store.delete_link(rec["phone"])
    return {"linked": False}


# ------------------------------------------------------------------ WhatsApp
@router.get("/whatsapp/webhook")
async def wa_verify(request: Request):
    q, s = request.query_params, get_settings()
    ok = (q.get("hub.mode") == "subscribe" and s.whatsapp_verify_token
          and hmac.compare_digest(q.get("hub.verify_token", ""), s.whatsapp_verify_token))
    if not ok:
        raise HTTPException(403, "verification failed")
    return PlainTextResponse(q.get("hub.challenge", ""))


def parse_whatsapp(payload: dict) -> list[dict]:
    """Meta payload -> [{phone, channel, type, text, caption, media_id, id}]. Status receipts and odd types handled."""
    out = []
    for entry in payload.get("entry", []):
        for ch in entry.get("changes", []):
            for m in (ch.get("value") or {}).get("messages", []) or []:
                phone = channels.normalize_phone(m.get("from", ""))
                if not phone:
                    continue                              # not a Bangladeshi mobile: ignore
                base = {"phone": phone, "channel": "whatsapp", "id": m.get("id"), "text": "", "caption": "", "media_id": None}
                t = m.get("type")
                if t == "text":
                    out.append({**base, "type": "text", "text": (m.get("text") or {}).get("body", "")})
                elif t == "image":
                    img = m.get("image") or {}
                    out.append({**base, "type": "image", "media_id": img.get("id"), "caption": img.get("caption", "")})
                else:                                     # audio, location, sticker...
                    out.append({**base, "type": "other"})
    return out


async def _run_whatsapp(msgs: list[dict]) -> None:
    for m in msgs:
        if m["type"] == "other":
            replies = ["দুঃখিত, এখন শুধু লেখা বা ছবি বুঝতে পারি। আপনার প্রশ্ন লিখে পাঠান।"]
        else:
            replies = await chat_flow.process_inbound(m)
        for r in replies:
            await channels.wa_send_text(m["phone"], r)


@router.post("/whatsapp/webhook")
async def wa_incoming(request: Request, background: BackgroundTasks):
    body = await request.body()
    if not channels.verify_signature(body, request.headers.get("x-hub-signature-256")):
        raise HTTPException(403, "bad signature")
    try:
        payload = await request.json()
    except Exception:                                     # noqa: BLE001
        raise HTTPException(400, "bad json")
    msgs = parse_whatsapp(payload)
    if msgs:
        background.add_task(_run_whatsapp, msgs)          # answer 200 fast; Meta retries slow webhooks
    return {"status": "ok"}


