"""CLI: show / learn / replay / supervise."""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from . import codex, loops, model
from .core import Journal

DEFAULT_JOURNAL = Path.home() / ".tastebook" / "journal.jsonl"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="tastebook")
    p.add_argument("--journal", default=str(DEFAULT_JOURNAL))
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    learn = sub.add_parser("learn")
    learn.add_argument("-n", type=int, default=3, help="how many recent episodes to distill")
    replay = sub.add_parser("replay")
    replay.add_argument("episode")
    sup = sub.add_parser("supervise")
    sup.add_argument("thread")
    sup.add_argument("--every", type=int, default=8)
    sup.add_argument("--interval", type=float, default=2.0)
    sup.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)

    j = Journal(a.journal)
    ask = model.chat()

    if a.cmd == "show":
        for e in j.playbook().entries.values():
            print(f"{e.taste.id}  {e.score:+d}  {e.taste.when} -> {e.taste.prefer}")
    elif a.cmd == "learn":
        eps = sorted(codex.episodes(), key=lambda e: e.id)[-a.n :]
        j.append(*loops.learn(eps, j.playbook(), ask))
        print(f"{len(j.playbook())} tastes")
    elif a.cmd == "replay":
        ep = next(e for e in codex.episodes() if e.id == a.episode)
        loops.steer(ep.signals, j.playbook(), ask, print)
    elif a.cmd == "supervise":
        path = codex.find(a.thread)
        if not path:
            print(f"no rollout for {a.thread}")
            return 1
        seen = 0
        while True:
            sigs = codex.signals(path)
            if len(sigs) >= seen + a.every:
                hit = loops.decide(sigs[-a.every :], j.playbook(), ask)
                if hit:
                    mark = "would inject" if a.dry_run else "inject"
                    if not a.dry_run:
                        codex.inject(a.thread, hit.prefer)
                    print(f"[{time.strftime('%H:%M:%S')}] {mark}: {hit.prefer}", flush=True)
                seen = len(sigs)
            time.sleep(a.interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
