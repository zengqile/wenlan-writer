from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx

from ..config import settings


class LLMError(RuntimeError):
    pass


@dataclass(slots=True)
class LLMResult:
    text: str
    mode: str
    model: str
    degraded: bool = False
    error: str | None = None


def _endpoint(base_url: str) -> str:
    base = base_url.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return f"{base}/chat/completions"


class LLMClient:
    """Small OpenAI-compatible client.

    The app intentionally does not depend on a vendor SDK. If no key is configured
    (or OFFLINE_MODE=1), callers receive an empty result with mode="offline" and use
    the deterministic composer instead.
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.api_key = (api_key if api_key is not None else settings.llm_api_key).strip()
        self.base_url = (base_url or settings.llm_base_url).strip()
        self.model = (model or settings.llm_model).strip()
        self.timeout = timeout or settings.llm_timeout

    @property
    def available(self) -> bool:
        return bool(self.api_key) and not settings.offline_mode

    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int = 2200,
        json_mode: bool = False,
    ) -> LLMResult:
        if not self.available:
            return LLMResult("", "offline", self.model)
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": settings.llm_temperature if temperature is None else temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        last_error = ""
        for attempt in range(2):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    response = client.post(
                        _endpoint(self.base_url),
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json",
                        },
                        json=body,
                    )
                if response.status_code == 400 and json_mode and "response_format" in body:
                    body.pop("response_format", None)
                    continue
                if response.status_code == 429 or response.status_code >= 500:
                    last_error = f"HTTP {response.status_code}"
                    time.sleep(0.8 * (attempt + 1))
                    continue
                response.raise_for_status()
                payload = response.json()
                content = (
                    payload.get("choices", [{}])[0].get("message", {}).get("content", "") or ""
                )
                if not content.strip():
                    raise LLMError("模型返回了空内容")
                return LLMResult(content.strip(), "model", self.model)
            except (httpx.HTTPError, ValueError, LLMError, KeyError) as exc:
                last_error = str(exc)
                if attempt == 0:
                    time.sleep(0.6)
        return LLMResult(
            "",
            "offline",
            self.model,
            degraded=True,
            error=last_error[:240] or "模型调用失败，已切换到本地写作引擎",
        )


def parse_json(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.S)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        value = json.loads(cleaned)
        return value if isinstance(value, dict) else None
    except ValueError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        try:
            value = json.loads(cleaned[start : end + 1])
            return value if isinstance(value, dict) else None
        except ValueError:
            return None
    return None


def engine_status() -> dict[str, Any]:
    client = LLMClient()
    return {
        "mode": "model" if client.available else "offline",
        "model": client.model if client.available else "local-composer-v2",
        "provider": "OpenAI-compatible" if client.available else "deterministic",
        "label": f"DeepSeek · {client.model}" if client.available else "本地演示引擎",
        "detail": (
            "已连接兼容 OpenAI 协议的大模型，框架、成稿与规则评审均由模型参与。"
            if client.available
            else "未配置模型密钥，使用确定性写作引擎与本地规则评审；配置后自动切换。"
        ),
    }
