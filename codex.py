"""Seams to a local Codex install: traces in, messages in."""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Iterator

from .core import Episode, Signal

ROOT = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "sessions"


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
    for path in sorted(Path(root or ROOT).rglob("rollout-*.jsonl*")):
        yield Episode(id=path.name.split(".")[0], signals=tuple(signals(path)))


def find(thread: str) -> Path | None:
    """The rollout file of a session, by id or name."""
    return next(ROOT.rglob(f"*{thread}*"), None)


def signals(path: str | Path) -> list[Signal]:
    """Signals of a rollout; a truncated compressed stream yields what is complete."""
    out = []
    for line in _lines(Path(path)):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        body = rec.get("payload", rec)
        kind = str(rec.get("type", "?"))
        if isinstance(body, dict) and "type" in body:
            kind += "/" + str(body["type"])
        out.append(Signal(kind, json.dumps(body, ensure_ascii=False)[:1500]))
    return out


def _lines(path: Path) -> Iterator[str]:
    raw = path.read_bytes()
    if path.suffix == ".zst":
        import zstandard

        out = bytearray()
        try:
            with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(raw), read_across_frames=True) as r:
                while chunk := r.read(1 << 20):
                    out += chunk
        except Exception:
            pass
        raw = bytes(out)
    yield from raw.decode("utf-8", "replace").splitlines()


def inject(thread: str, text: str) -> None:
    """The act seam: put one message into an existing Codex session."""
    subprocess.run([_exe(), "queue", "--thread", thread, "--message", text], check=True)
