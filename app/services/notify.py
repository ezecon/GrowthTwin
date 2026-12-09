
"""SMS service supporting simulated, webhook, and Nishchit providers."""

import re
import hashlib

import httpx

from ..core.config import get_settings

PHONE_RE = re.compile(r"^(\+?88)?01[3-9]\d{8}$")


def valid_phone(p: str) -> bool:
    return bool(PHONE_RE.fullmatch(p or ""))


def mask(phone: str) -> str:
    return (phone[:4] + "****" + phone[-2:]) if phone else ""


def _to_e164(phone: str) -> str:
    """Convert supported Bangladeshi phone formats to E.164."""
    digits = re.sub(r"\D", "", phone or "")

    if len(digits) == 11 and digits.startswith("01"):
        return "+88" + digits

    if len(digits) == 13 and digits.startswith("880"):
        return "+" + digits

    raise ValueError("Invalid Bangladesh phone number")


async def send_sms(phone: str, text: str, idempotency_key: str | None = None) -> str:
    """Returns 'accepted' | 'sent' | 'failed' | 'simulated'. Never raises."""
    s = get_settings()

    if not valid_phone(phone):
        return "failed"

    if s.sms_provider == "webhook" and s.sms_webhook_url:
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                response = await client.post(
                    s.sms_webhook_url,
                    json={"to": phone, "text": text[:300]},
                )
            return "sent" if response.is_success else "failed"
        except Exception:  # noqa: BLE001
            return "failed"

    if s.sms_provider == "nishchit":
        if not s.nishchit_api_key:
            return "failed"

        try:
            recipient = _to_e164(phone)
            headers = {
                "Authorization": f"Bearer {s.nishchit_api_key}",
                "Content-Type": "application/json",
                # Stable key supplied by the caller prevents duplicate alerts on safe retries.
                "Idempotency-Key": (idempotency_key or hashlib.sha256((recipient + "\0" + text).encode("utf-8")).hexdigest())[:64],
            }
            payload = {
                "to": recipient,
                "body": text[:s.sms_max_chars],
            }

            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.post(
                    s.nishchit_api_url,
                    headers=headers,
                    json=payload,
                )

            if response.status_code == 201:
                return "accepted"

            return "failed"

        except Exception:  # noqa: BLE001
            return "failed"

    return "simulated"

