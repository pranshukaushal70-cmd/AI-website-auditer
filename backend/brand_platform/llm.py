"""Optional bounded JSON-only model enhancement. No crawled page text is sent to providers."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .config import read_secret


class StepResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    check_id: str = Field(min_length=3, max_length=100)
    steps: list[str] = Field(min_length=1, max_length=3)


@dataclass(frozen=True)
class ModelResult:
    response: StepResponse
    input_tokens: int
    output_tokens: int


class LLMProvider(Protocol):
    name: str

    def complete(self, check_id: str, deterministic_fix: str) -> ModelResult: ...


def _parse(raw: str, expected_id: str, input_tokens: int = 0, output_tokens: int = 0) -> ModelResult:
    try:
        parsed = StepResponse.model_validate_json(raw)
    except (ValidationError, ValueError) as exc:
        raise ValueError("Model returned invalid structured JSON") from exc
    if parsed.check_id != expected_id or any(len(step) > 350 or not step.strip() or
        re.search(r"guarantee|ranking (gain|improvement)|citation probability", step, re.I) for step in parsed.steps):
        raise ValueError("Model response failed bounded evidence validation")
    return ModelResult(parsed, max(0, input_tokens), max(0, output_tokens))


def _post(url: str, payload: dict, timeout: float, headers: dict | None = None) -> dict:
    request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json", **(headers or {})}, method="POST")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read(64_000).decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in (400, 401, 403, 404, 429):
                raise RuntimeError(f"Provider rejected request (HTTP {exc.code})") from exc
            if attempt == 2:
                raise RuntimeError("Provider unavailable") from exc
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            if attempt == 2:
                raise RuntimeError("Provider unavailable") from exc
        time.sleep(0.25 * (2 ** attempt))
    raise RuntimeError("Provider unavailable")


def _prompt(check_id: str, fix: str) -> str:
    # Only trusted deterministic check identifiers and fixed remediation text enter the prompt.
    return ("Return only a JSON object with keys check_id and steps (1-3 short implementation steps). "
            "Do not assert ranking gains or add new audit facts. "
            + json.dumps({"check_id": check_id, "verified_fix": fix}))


class GeminiProvider:
    name = "gemini"

    def __init__(self, key: str, model: str = "gemini-3.5-flash-lite", timeout: float = 5):
        self.key, self.model, self.timeout = key, model, timeout

    def complete(self, check_id: str, deterministic_fix: str) -> ModelResult:
        # Fixed Google host and model path; environment input cannot change the host.
        if not self.model.replace("-", "").replace(".", "").isalnum():
            raise ValueError("Invalid Gemini model name")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body = _post(url, {"contents": [{"parts": [{"text": _prompt(check_id, deterministic_fix)}]}],
                           "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 256}},
                     self.timeout, {"x-goog-api-key": self.key})
        raw = body["candidates"][0]["content"]["parts"][0]["text"]
        usage = body.get("usageMetadata", {})
        return _parse(raw, check_id, usage.get("promptTokenCount", 0), usage.get("candidatesTokenCount", 0))


class OllamaProvider:
    name = "ollama"

    def __init__(self, model: str, timeout: float = 5):
        self.model, self.timeout = model, timeout

    def complete(self, check_id: str, deterministic_fix: str) -> ModelResult:
        body = _post("http://127.0.0.1:11434/api/generate",
                     {"model": self.model, "prompt": _prompt(check_id, deterministic_fix), "stream": False,
                      "format": "json", "options": {"num_predict": 256}}, self.timeout)
        return _parse(body["response"], check_id, body.get("prompt_eval_count", 0), body.get("eval_count", 0))


def configured_provider() -> LLMProvider | None:
    key = read_secret("GEMINI_API_KEY")
    if key:
        return GeminiProvider(key, os.environ.get("BRAND_PLATFORM_GEMINI_MODEL", "gemini-3.5-flash-lite"))
    model = os.environ.get("BRAND_PLATFORM_OLLAMA_MODEL")
    return OllamaProvider(model) if model else None


def enhance(recommendations: list[dict], provider: LLMProvider | None = None) -> dict:
    provider = provider if provider is not None else configured_provider()
    result = {"provider": "deterministic", "status": "fallback", "token_usage": {"input": 0, "output": 0},
              "recommendations": recommendations}
    if provider is None:
        return result
    try:
        cap = min(5, max(0, int(os.environ.get("BRAND_PLATFORM_LLM_MAX_REQUESTS", "3"))))
    except ValueError:
        cap = 0
    if cap == 0:
        return result
    updated = [dict(r) for r in recommendations]
    successes = 0
    for rec in updated[:cap]:
        try:
            response = provider.complete(rec["check_id"], rec["implementation_steps"][0])
            rec["implementation_steps"] = response.response.steps
            rec["ai_generated_steps"] = True
            result["token_usage"]["input"] += response.input_tokens
            result["token_usage"]["output"] += response.output_tokens
            successes += 1
        except (RuntimeError, ValueError, KeyError, IndexError, TypeError):
            # Per-recommendation failure leaves the verified deterministic action intact.
            continue
    result.update({"provider": provider.name if successes else "deterministic",
                   "status": "enhanced" if successes == cap else "partial" if successes else "fallback",
                   "recommendations": updated})
    return result
