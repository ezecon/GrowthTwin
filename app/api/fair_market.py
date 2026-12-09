
import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..core.auth import User, current_user
from ..fair_market.agents import answer
from ..fair_market.core import sb
from ..fair_market.refresh import maybe_refresh

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/fair-market", tags=["Fair Market"])


class FairMarketQuestion(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    history: list[str] = Field(default_factory=list, max_length=4)


@router.post("/ask")
def ask_fair_market(
    payload: FairMarketQuestion,
    user: User = Depends(current_user)
):
    try:
        maybe_refresh()

        results = answer(
            payload.question,
            [h[:200] for h in payload.history[-2:]]
        )

        for result in results:
            try:
                sb().table("queries").insert({
                    "question": payload.question[:500],
                    "crop": result.get("crop"),
                    "offer": result.get("offer"),
                    "verdict": (result.get("facts") or {}).get("verdict"),
                }).execute()
            except Exception:
                logger.exception("Failed to save Fair Market query")

        return {"results": results}

    except Exception as exc:
        logger.exception("FAIR MARKET REQUEST FAILED")

        raise HTTPException(
            status_code=503,
            detail="Fair Market temporarily unavailable. Check server logs."
        ) from exc
