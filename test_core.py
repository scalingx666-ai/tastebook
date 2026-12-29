"""No dependencies. Run: python3 -m tastebook.test_core"""
from __future__ import annotations

import tempfile
from pathlib import Path

from . import loops
from .core import Episode, Event, Journal, Signal, Taste, fold


def fake(reply: str):
    return lambda prompt: reply


def run() -> None:
    t = Taste(when="w", prefer="p", why="y", origin="ep1")
    ev = [Event("add", taste=t), Event("vote", id=t.id, delta=1)]

    book = fold(ev)
    assert len(book) == 1 and book.entries[t.id].score == 1
    assert fold(ev[:1]).entries[t.id].score == 0, "fold must not mutate"
    assert len(fold(ev + [Event("retire", id=t.id)])) == 0

    reply = (
        'noise [{"op":"add","taste":{"when":"w","prefer":"p"}},'
        '{"op":"vote"},{"op":"vote","id":"x","delta":-1}]'
    )
    parsed = loops.parse(reply)
    assert len(parsed) == 2 and parsed[0].taste.when == "w" and parsed[1].delta == -1
    assert loops.parse("not json") == []

    ep = Episode("e1", (Signal("tool", "x"),))
    assert len(list(loops.learn([ep], book, fake(reply)))) == 2

    acted: list[str] = []
    loops.steer([Signal("tool", "x")], book, fake(t.id), acted.append, every=1)
    assert acted == ["p"]
    loops.steer([Signal("tool", "x")], book, fake("-"), acted.append, every=1)
    assert acted == ["p"], "unknown id must not fire"

    with tempfile.TemporaryDirectory() as d:
        j = Journal(Path(d) / "j.jsonl")
        j.append(*ev)
        assert j.playbook().entries[t.id].score == 1

    print("ok")


if __name__ == "__main__":
    run()
