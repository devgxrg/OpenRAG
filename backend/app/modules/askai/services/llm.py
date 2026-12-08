# The LLM only words the answer. It decides nothing: not relevance, not citations, not support.
# Groq free tier, three models in turn because each has its own daily quota.
import logging
import re
from typing import Dict, List, Optional, Tuple

import httpx

from app.config import settings
from app.core import status

logger = logging.getLogger(__name__)

URL = "https://api.groq.com/openai/v1/chat/completions"
# lowest reasoning each model allows: it's rewording, not thinking
MODELS = [
    ("openai/gpt-oss-120b", {"reasoning_effort": "low"}),
    ("openai/gpt-oss-20b", {"reasoning_effort": "low"}),
    ("qwen/qwen3.8-27b", {"reasoning_effort": "none"}),
]
_THINK = re.compile(r"<think>.*?</think>", re.S)


def phrase(messages: List[Dict]) -> Optional[Tuple[str, str]]:
    if not settings.GROQ_API_KEY:
        return None
    for model, extra in MODELS:
        try:
            r = httpx.post(
                URL,
                headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
                json={"model": model, "messages": messages, "temperature": 0.2, "max_tokens": 800, **extra},
                timeout=30,
            )
            r.raise_for_status()
            text = _THINK.sub("", r.json()["choices"][0]["message"].get("content") or "").strip()
            if text:
                status.set_notice("llm", None if model == MODELS[0][0] else status.LLM_BACKUP)
                return text, model
        except Exception as e:  # quota, 5xx, timeout: try the next one
            logger.warning("Groq %s failed: %s", model, type(e).__name__ if not isinstance(e, httpx.HTTPStatusError) else e.response.status_code)
    status.set_notice("llm", status.LLM_DOWN)
    return None
