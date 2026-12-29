"""The model seam: any OpenAI-compatible provider in ~/.minimax/config.yaml.

    ask = model.chat()          # -> Callable[[str], str]

One prompt in, one reply out. Nothing else is known about the model here.
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path
from typing import Callable

CONFIG = Path(os.environ.get("TASTEBOOK_CONFIG", str(Path.home() / ".minimax" / "config.yaml")))
PROVIDER = os.environ.get("TASTEBOOK_PROVIDER", "doubao-seed-evolving")
MODEL = os.environ.get("TASTEBOOK_MODEL", "deepseek-v4-1-flash-1214-261214")


def chat(model: str | None = None, provider: str | None = None, temperature: float = 0.2) -> Callable[[str], str]:
    """A Model: one chat completion against a provider in the local config."""
    cfg = _provider(provider or PROVIDER)
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    key = cfg["api_key"]
    mid = model or MODEL

    def call(prompt: str) -> str:
        body = {
            "model": mid,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 32768,
            "temperature": temperature,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=600) as r:
            d = json.load(r)
        return d["choices"][0]["message"]["content"] or ""

    return call


def _provider(name: str) -> dict:
    import yaml

    d = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    o = d["custom_provider"][name]["options"]
    return {"base_url": o["baseURL"], "api_key": o["apiKey"]}
