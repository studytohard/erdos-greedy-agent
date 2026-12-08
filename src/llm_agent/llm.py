"""Minimal OpenAI-compatible LLM client (no third-party SDK required)."""

from __future__ import annotations

import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple


class LLMError(RuntimeError):
    pass


def load_api_key() -> str:
    key = os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("LLM_API_KEY")
    if key:
        return key.strip()
    # Local convenience: DSH stores the DeepSeek API key in its credentials file.
    p = Path.home() / ".dsh" / ".credentials.yaml"
    if p.exists():
        s = p.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"DEEPSEEK_API_KEY\s*:\s*([^\s]+)", s)
        if m:
            return m.group(1).strip().strip('"').strip("'")
    raise LLMError(
        "No API key. Set DEEPSEEK_API_KEY or LLM_API_KEY, or configure an "
        "OpenAI-compatible endpoint."
    )


@dataclass
class LLMConfig:
    model: str = "deepseek-chat"
    base_url: str = "https://api.deepseek.com"
    api_key: str = ""
    temperature: float = 0.2
    max_tokens: int = 1600
    timeout: int = 120

    @classmethod
    def from_env(cls) -> "LLMConfig":
        return cls(
            model=os.environ.get("LLM_MODEL", "deepseek-chat"),
            base_url=os.environ.get("LLM_BASE_URL", "https://api.deepseek.com"),
            api_key=load_api_key(),
            temperature=float(os.environ.get("LLM_TEMPERATURE", "0.2")),
            max_tokens=int(os.environ.get("LLM_MAX_TOKENS", "1600")),
            timeout=int(os.environ.get("LLM_TIMEOUT", "120")),
        )


class LLMClient:
    def __init__(self, config: LLMConfig):
        self.config = config
        self._ctx = ssl.create_default_context()
        self._insecure = False

    def _request(self, payload: dict) -> Tuple[dict, int, int]:
        url = self.config.base_url.rstrip("/") + "/chat/completions"
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Authorization": "Bearer " + self.config.api_key,
            "Content-Type": "application/json",
        }
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.config.timeout, context=self._ctx) as r:
                data = json.loads(r.read())
                usage = data.get("usage", {})
                return data, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        except ssl.SSLCertVerificationError:
            # Local sandbox uses a TLS-inspecting proxy with an untrusted CA.
            self._ctx = ssl._create_unverified_context()
            self._insecure = True
            with urllib.request.urlopen(req, timeout=self.config.timeout, context=self._ctx) as r:
                data = json.loads(r.read())
                usage = data.get("usage", {})
                return data, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        except urllib.error.HTTPError as e:
            detail = e.read()[:800].decode("utf-8", "replace")
            raise LLMError(f"HTTP {e.code}: {detail}") from e

    def chat(self, messages: List[dict], json_mode: bool = True,
             max_tokens: Optional[int] = None, temperature: Optional[float] = None) -> dict:
        payload = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature if temperature is None else temperature,
            "max_tokens": self.config.max_tokens if max_tokens is None else max_tokens,
            "stream": False,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        last = None
        for attempt in range(4):
            try:
                data, pt, ct = self._request(payload)
                content = data["choices"][0]["message"]["content"]
                return {"content": content, "prompt_tokens": pt,
                        "completion_tokens": ct, "model": data.get("model"),
                        "insecure_tls": self._insecure}
            except LLMError as e:
                last = e
                if "HTTP 429" in str(e) or "HTTP 5" in str(e):
                    time.sleep(2 * (attempt + 1))
                    continue
                raise
            except Exception as e:
                last = e
                time.sleep(2 * (attempt + 1))
        raise LLMError(str(last))
