"""Codex UserPromptSubmit hook: inject the taste that matches this prompt.

Codex runs `python3 -m tastebook.hook` with the event JSON on stdin; when a taste
fires we print the hookSpecificOutput that carries additionalContext into the turn.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from . import loops, model
from .core import Journal, Signal

JOURNAL = Path(os.environ.get("TASTEBOOK_JOURNAL", str(Path.home() / ".tastebook" / "journal.jsonl")))


def main() -> None:
    try:
        ev = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return
    prompt = ev.get("prompt") or ""
    if not prompt.strip():
        return
    book = Journal(JOURNAL).playbook()
    if not book.live():
        return
    hit = loops.decide([Signal("prompt", prompt)], book, model.chat())
    if not hit:
        return
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": f"[tastebook] 相关品味 ({hit.id}) 命中：当 {hit.when} → {hit.prefer}",
                }
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
