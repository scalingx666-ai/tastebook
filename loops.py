"""The two verbs: learn (offline) and steer (online).

The prompt is the only place judgement is written down -- the code only wires.
"""
from __future__ import annotations

import json
from string import Template
from typing import Iterable, Iterator

from .core import Act, Episode, Event, Model, Playbook, Signal, Taste, apply

DISTILL = Template("""你正在读一段 AI 研究 agent 的真实执行轨迹。请提炼能迁移到下次研究判断的
条件式偏好（品味），只输出一个 JSON 数组，元素为以下之一：

  {"op":"add","taste":{"when":"…","prefer":"…","why":"…","origin":"$eid"}}
  {"op":"vote","id":"<已有条目 id>","delta":1 或 -1}
  {"op":"retire","id":"<已有条目 id>"}

要求：
- when 是执行中可判断的情境（例："当连续多轮只调超参而结果不再变化时"），不是"要严谨"这类空话。
- prefer 写该情境下该怎么做或该避开什么，不要含本题的具体数字。
- why 写这条轨迹里支持它的证据。
- 已有条目同义就 vote，不重复 add；确实没有可提炼的就输出 []。

已有品味（id | 分数 | 触发情境 | 偏好）：
$book

轨迹 $eid：
$trace
""")

STEER = Template("""当前轨迹近况：
$trace

可用品味（id | 分数 | 触发情境 | 偏好）：
$book

只回答一个条目 id：此刻哪一条品味适用；都不适用就回答 -。""")


def learn(episodes: Iterable[Episode], book: Playbook, model: Model, distill_fn=None) -> Iterator[Event]:
    """Distill each episode into events; `book` stays current as events stream out."""
    distill_fn = distill_fn or distill
    for ep in episodes:
        for e in distill_fn(ep, book, model):
            book = apply(book, e)
            yield e


def distill(episode: Episode, book: Playbook, model: Model) -> list[Event]:
    prompt = DISTILL.substitute(book=_brief(book), eid=episode.id, trace=_show(episode))
    return parse(model(prompt))


def steer(signals: Iterable[Signal], book: Playbook, judge: Model, act: Act, *, every: int = 8) -> None:
    """Watch a live stream; every `every` signals, ask the judge whether a taste applies."""
    window: list[Signal] = []
    for i, s in enumerate(signals, 1):
        window = (window + [s])[-every:]
        if i % every:
            continue
        hit = decide(window, book, judge)
        if hit:
            act(hit.prefer)


def decide(window: list[Signal], book: Playbook, judge: Model) -> Taste | None:
    """Which live taste, if any, applies to this window of signals."""
    reply = judge(STEER.substitute(trace=_show(window), book=_brief(book))).strip()
    return next((t for t in book.live() if t.id == reply), None)


def parse(reply: str) -> list[Event]:
    """Read events out of a model reply; anything malformed is dropped, not guessed."""
    lo, hi = reply.find("["), reply.rfind("]")
    if lo < 0 or hi <= lo:
        return []
    try:
        raw = json.loads(reply[lo : hi + 1])
    except json.JSONDecodeError:
        return []
    events = []
    for d in raw:
        op = d.get("op")
        t = d.get("taste") or {}
        if op == "add" and t.get("when") and t.get("prefer"):
            events.append(
                Event(
                    "add",
                    taste=Taste(
                        when=t["when"],
                        prefer=t["prefer"],
                        why=t.get("why", ""),
                        origin=t.get("origin", ""),
                    ),
                )
            )
        elif op in ("vote", "retire") and d.get("id"):
            events.append(Event(op, id=d["id"], delta=int(d.get("delta", 0))))
    return events


def _brief(book: Playbook) -> str:
    rows = [f"{e.taste.id} | {e.score:+d} | {e.taste.when} | {e.taste.prefer}" for e in book.entries.values() if e.alive]
    return "\n".join(rows) or "(empty)"


def _show(x: Episode | list[Signal], budget: int = 24000) -> str:
    sigs = x.signals if isinstance(x, Episode) else x
    return "\n".join(f"[{s.kind}] {s.text}" for s in sigs)[-budget:]
