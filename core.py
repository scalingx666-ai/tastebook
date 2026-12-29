"""Taste as data.

    learn   episodes     -> events   (a model turns experience into conditional preference)
    steer   state + book -> act      (a model decides which preference applies now)

One append-only journal is the single source of truth; a Playbook is its fold.
Nothing here knows about LLMs, files, or Codex -- those are injected seams.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Iterator, Literal

Model = Callable[[str], str]
Act = Callable[[str], None]


@dataclass(frozen=True)
class Signal:
    """One observable moment: what kind of thing happened, and what it was."""

    kind: str
    text: str


@dataclass(frozen=True)
class Episode:
    """A run: an ordered trail of signals, and its outcome once known."""

    id: str
    signals: tuple[Signal, ...]
    outcome: str | None = None


@dataclass(frozen=True)
class Taste:
    """A conditional preference: when `when` holds, prefer `prefer`."""

    when: str
    prefer: str
    why: str = ""
    origin: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])


@dataclass(frozen=True)
class Event:
    """The only way a playbook ever changes."""

    op: Literal["add", "vote", "retire"]
    taste: Taste | None = None
    id: str = ""
    delta: int = 0


@dataclass(frozen=True)
class Entry:
    taste: Taste
    score: int = 0
    alive: bool = True


@dataclass(frozen=True)
class Playbook:
    entries: dict[str, Entry] = field(default_factory=dict)

    def live(self) -> list[Taste]:
        return [e.taste for e in self.entries.values() if e.alive]

    def __len__(self) -> int:
        return len(self.live())


def apply(book: Playbook, e: Event) -> Playbook:
    entries = dict(book.entries)
    if e.op == "add" and e.taste:
        entries[e.taste.id] = Entry(e.taste)
    elif e.op == "vote" and e.id in entries:
        old = entries[e.id]
        entries[e.id] = Entry(old.taste, old.score + e.delta, old.alive)
    elif e.op == "retire" and e.id in entries:
        old = entries[e.id]
        entries[e.id] = Entry(old.taste, old.score, False)
    return Playbook(entries)


def fold(events: Iterable[Event]) -> Playbook:
    book = Playbook()
    for e in events:
        book = apply(book, e)
    return book


class Journal:
    """Append-only JSONL; the playbook is derived, never stored separately."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def append(self, *events: Event) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            for e in events:
                f.write(json.dumps(_out(e), ensure_ascii=False) + "\n")

    def events(self) -> Iterator[Event]:
        if not self.path.exists():
            return
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                yield _in(json.loads(line))

    def playbook(self) -> Playbook:
        return fold(self.events())


def _out(e: Event) -> dict:
    d: dict = {"op": e.op}
    if e.taste:
        d["taste"] = asdict(e.taste)
    if e.id:
        d["id"] = e.id
    if e.delta:
        d["delta"] = e.delta
    return d


def _in(d: dict) -> Event:
    t = Taste(**d["taste"]) if "taste" in d else None
    return Event(op=d["op"], taste=t, id=d.get("id", ""), delta=d.get("delta", 0))
