"""Codex hook: a doctor that reads the would-be or just-done tool call against the playbook.

UserPromptSubmit is the entry gate; this one is the in-flight doctor:
  PreToolUse  -> if a taste fires, deny the call with a reason (model must fix it)
  PostToolUse -> if a taste fires, replace the tool result with feedback (decision=block)
Codex runs `python3 -m tastebook.doctor` with the event JSON on stdin.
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
    hook = str(ev.get("hook_event_name", ""))
    tool = str(ev.get("tool_name", ""))
    text = json.dumps(ev.get("tool_input") or {}, ensure_ascii=False)[:6000]
    if not text.strip():
        return
    book = Journal(JOURNAL).playbook()
    if not book.live():
        return
    hit = loops.decide([Signal(f"tool:{tool}", text)], book, model.chat())
    log = os.environ.get("TASTEBOOK_DOCTOR_LOG")
    if log:
        Path(log).open("a", encoding="utf-8").write(json.dumps({"hook": hook, "tool": tool, "hit": hit.id if hit else None}, ensure_ascii=False) + "\n")
    if not hit:
        return
    msg = f"[tastebook doctor] 这一步违反了品味 ({hit.id})：{hit.prefer}。除非用户明确要求，否则请改成符合它的写法再继续。"
    if hook == "PreToolUse":
        out = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": msg}}
    else:
        out = {"decision": "block", "reason": msg}
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
