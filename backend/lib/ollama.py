"""Optional Ollama integration (project plan, phase 9) - zero-budget and fail-safe.

Rules:
- If Ollama is not installed/running, nothing breaks: `ollama_status()` reports it
  and the rule-based engine answers everything (see lib/chatbot.py).
- The AI may ONLY classify a message into a fixed intent label. It never touches
  appointment data and can never bypass backend validation.
"""

import logging
import os
import time

import httpx

logger = logging.getLogger(__name__)

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "")  # pin one, else auto-pick the first

INTENT_LABELS = [
    "book",
    "cancel",
    "reschedule",
    "availability",
    "fees",
    "payment",
    "human",
    "my_appointments",
    "faq",
    "greeting",
    "other",
]

_PROMPT = (
    "You classify clinic chat messages. Reply with EXACTLY ONE word from this list: "
    "{labels}. Message: \"{msg}\". Reply with one word only."
)

_cache: dict = {"ts": 0.0, "available": False, "model": None}
_TTL = 30.0


def ollama_status(refresh: bool = False) -> dict:
    """Probe localhost Ollama (max 0.8s). Cached 30s so the chat stays snappy."""
    if not refresh and time.time() - _cache["ts"] < _TTL:
        return {"available": _cache["available"], "model": _cache["model"]}
    available, model = False, None
    try:
        with httpx.Client(timeout=0.8) as client:
            r = client.get(f"{OLLAMA_URL}/api/tags")
            r.raise_for_status()
            models = r.json().get("models", [])
            if models:
                available = True
                model = OLLAMA_MODEL or models[0].get("name")
    except Exception:
        available = False
    _cache.update({"ts": time.time(), "available": available, "model": model})
    if not available:
        logger.info("Ollama not detected at %s - using the rule-based engine.", OLLAMA_URL)
    return {"available": available, "model": model}


def classify_intent(message: str) -> str | None:
    """Ask local Ollama for an intent label. Returns None on any failure (fallback)."""
    status = ollama_status()
    if not status["available"] or not status["model"]:
        return None
    try:
        with httpx.Client(timeout=3.0) as client:
            r = client.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": status["model"],
                    "prompt": _PROMPT.format(
                        labels=", ".join(INTENT_LABELS), msg=message[:300]
                    ),
                    "stream": False,
                    "options": {"num_predict": 6, "temperature": 0},
                },
            )
            r.raise_for_status()
            text = r.json().get("response", "").strip().lower()
    except Exception:
        logger.info("Ollama classify failed - falling back to rules.")
        return None
    for label in INTENT_LABELS:
        if label in text:
            return label
    return None
