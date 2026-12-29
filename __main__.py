"""CLI: show / learn / replay."""
from __future__ import annotations

import argparse

from . import codex, loops
from .core import Journal


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="tastebook")
    p.add_argument("--journal", default="tastebook.jsonl")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    learn = sub.add_parser("learn")
    learn.add_argument("-n", type=int, default=3, help="how many recent episodes to distill")
    replay = sub.add_parser("replay")
    replay.add_argument("episode")
    a = p.parse_args(argv)

    j = Journal(a.journal)
    if a.cmd == "show":
        for e in j.playbook().entries.values():
            print(f"{e.taste.id}  {e.score:+d}  {e.taste.when} -> {e.taste.prefer}")
    elif a.cmd == "learn":
        eps = sorted(codex.episodes(), key=lambda e: e.id)[-a.n :]
        j.append(*loops.learn(eps, j.playbook(), codex.ask))
        print(f"{len(j.playbook())} tastes")
    elif a.cmd == "replay":
        ep = next(e for e in codex.episodes() if e.id == a.episode)
        loops.steer(ep.signals, j.playbook(), codex.ask, print)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
