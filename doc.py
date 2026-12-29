"""The playbook as a document a person can edit.

The journal is the source of truth; the document is its readable projection.
Edit it, and the next sync() turns the difference into events.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from .core import Entry, Event, Journal, Playbook, Taste

DOC = Path(os.environ.get("TASTEBOOK_DOC", str(Path.home() / ".tastebook" / "playbook.md")))

HEAD = """# tastebook

> 直接改这个文件：改 when / prefer / why；删掉一整段 = 淘汰；新加一段（id 留空自动生成）= 新增条目。
> 下次 sync 生效。
"""


def render(book: Playbook) -> str:
    blocks = [HEAD]
    for e in book.entries.values():
        tag = "" if e.alive else " (retired)"
        blocks.append(
            f"## {e.taste.id}{tag}\n\n"
            f"- score: {e.score:+d}\n"
            f"- when: {e.taste.when}\n"
            f"- prefer: {e.taste.prefer}\n"
            f"- why: {e.taste.why}\n"
            f"- origin: {e.taste.origin}\n"
        )
    return "\n".join(blocks).rstrip() + "\n"


def parse(text: str) -> Playbook:
    entries: dict[str, Entry] = {}
    for block in re.split(r"(?m)^## ", text)[1:]:
        lines = block.splitlines()
        head = lines[0].strip()
        m = re.match(r"([0-9a-f]{8})", head)
        alive = "(retired)" not in head
        fields: dict[str, str] = {}
        for line in lines[1:]:
            k, _, v = line.partition(":")
            k = k.lstrip("- ").strip()
            if k in ("when", "prefer", "why", "score", "origin"):
                fields[k] = v.strip()
        if not fields.get("when") or not fields.get("prefer"):
            continue
        tid = m.group(1) if m else ""
        t = Taste(
            when=fields["when"],
            prefer=fields["prefer"],
            why=fields.get("why", ""),
            origin=fields.get("origin", ""),
            **({"id": tid} if tid else {}),
        )
        try:
            score = int(fields.get("score", "0") or 0)
        except ValueError:
            score = 0
        entries[t.id] = Entry(t, score, alive)
    return Playbook(entries)


def diff(old: Playbook, new: Playbook) -> list[Event]:
    events: list[Event] = []
    for tid, en in new.entries.items():
        o = old.entries.get(tid)
        if o is None:
            events.append(Event("add", taste=en.taste))
        elif en.taste != o.taste:
            events.append(Event("add", taste=en.taste))
            if o.score:
                events.append(Event("vote", id=tid, delta=o.score))
        elif en.alive != o.alive:
            events.append(Event("add", taste=en.taste) if en.alive else Event("retire", id=tid))
        elif en.score != o.score:
            events.append(Event("vote", id=tid, delta=en.score - o.score))
    events += [Event("retire", id=tid) for tid in old.entries if tid not in new.entries]
    return events


def sync(j: Journal, path: str | Path = DOC) -> list[Event]:
    """Apply human edits (if any) to the journal, then re-render the document.

    The diff is taken against the last rendered snapshot, never against the live
    journal -- otherwise a freshly learned taste would look like a deletion.
    """
    p = Path(path)
    snap = p.with_suffix(p.suffix + ".snap")
    book = j.playbook()
    events: list[Event] = []
    if p.exists() and snap.exists():
        events = diff(parse(snap.read_text(encoding="utf-8")), parse(p.read_text(encoding="utf-8")))
        if events:
            j.append(*events)
            book = j.playbook()
    text = render(book)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    snap.write_text(text, encoding="utf-8")
    return events
