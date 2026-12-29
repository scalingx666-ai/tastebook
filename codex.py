"""Seams to a local Codex install: traces in, messages in, completions out."""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Iterator

from .core import Episode, Signal


def _exe() -> str:
    """Where Codex is: env first, then ~/.codex/config.toml, then PATH."""
    if os.environ.get("CODEX_CLI"):
        return os.environ["CODEX_CLI"]
    conf = Path.home() / ".codex" / "config.toml"
    if conf.exists():
        m = re.search(r'^\s*CODEX_CLI_PATH\s*=\s*"([^"]+)"', conf.read_text(encoding="utf-8"), re.M)
        if m:
            return m.group(1)
    return "codex"


def episodes(root: str | Path | None = None) -> Iterator[Episode]:
    """Every recorded rollout, oldest first. Schema-agnostic on purpose."""
    root = Path(root or Path.home() / ".codex" / "sessions")
    for path in sorted(root.rglob("rollout-*.jsonl*")):
        yield Episode(id=path.name.split(".")[0], signals=tuple(_signals(path)))


def _signals(path: Path) -> Iterator[Signal]:
    for line in _lines(path):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        body = rec.get("payload", rec)
        kind = str(rec.get("type", "?"))
        if isinstance(body, dict) and "type" in body:
            kind += "/" + str(body["type"])
        yield Signal(kind, json.dumps(body, ensure_ascii=False)[:1500])


def _lines(path: Path) -> Iterator[str]:
    raw = path.read_bytes()
    if path.suffix == ".zst":
        import zstandard  # optional: only needed for compressed rollouts
        raw = zstandard.ZstdDecompressor().decompress(raw, max_output_size=1 << 28)
    yield from raw.decode("utf-8", "replace").splitlines()


def inject(thread: str, text: str) -> None:
    """The act seam: put one message into an existing Codex session."""
    subprocess.run([_exe(), "queue", "--thread", thread, "--message", text], check=True)


def ask(prompt: str, model: str | None = None) -> str:
    """The model seam: one ephemeral completion via `codex exec`."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "reply.txt"
        cmd = [_exe(), "exec", "--ephemeral", "--skip-git-repo-check", "-o", str(out)]
        cmd += ["-m", model] if model else []
        subprocess.run(cmd + ["-"], input=prompt, text=True, capture_output=True, check=True)
        return out.read_text(encoding="utf-8").strip()
