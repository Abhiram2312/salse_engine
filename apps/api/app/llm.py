import json
import re
import threading
from typing import Any

import httpx

from app.config import settings
from app.runtime import consume_llm


class LlmError(RuntimeError):
    pass


_INFERENCE_LOCK = threading.Lock()


def _extract_json(text: str) -> Any:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"(\{.*\}|\[.*\])", cleaned, flags=re.DOTALL)
        if not match:
            raise LlmError("Local model did not return JSON.")
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError as exc:
            raise LlmError("Local model returned malformed JSON.") from exc


def chat_json(system_prompt: str, user_prompt: str) -> Any:
    consume_llm()
    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": settings.llm_model,
        "temperature": 0.1,
        "max_tokens": settings.llm_max_tokens,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }
    with _INFERENCE_LOCK:
        try:
            with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                response = client.post(url, json=payload, headers=headers)
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise LlmError(
                f"Local LLM timed out after {settings.llm_timeout_seconds} seconds."
            ) from exc
        except httpx.ConnectError as exc:
            raise LlmError(
                "Could not connect to the local LLM. Start Ollama or LM Studio and confirm LLM_BASE_URL."
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise LlmError(
                f"Local LLM returned HTTP {exc.response.status_code}."
            ) from exc
        except httpx.HTTPError as exc:
            raise LlmError(f"Local LLM request failed: {exc.__class__.__name__}.") from exc

        data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LlmError("Local LLM response was missing message content.") from exc
        return _extract_json(content)
