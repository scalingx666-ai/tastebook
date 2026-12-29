"""CLI: show / learn / replay / supervise."""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from . import agent, codex, doc, loops, model
from .core import Episode, Journal

DEFAULT_JOURNAL = Path.home() / ".tastebook" / "journal.jsonl"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="tastebook")
    p.add_argument("--journal", default=str(DEFAULT_JOURNAL))
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    sub.add_parser("sync")
    watch = sub.add_parser("watch")
    watch.add_argument("--interval", type=float, default=2.0)
    watch.add_argument("--settle", type=float, default=5.0)
    watch.add_argument("--distiller", choices=["agent", "llm"], default="agent")
    learn = sub.add_parser("learn")
    learn.add_argument("-n", type=int, default=3, help="how many recent episodes to distill")
    learn.add_argument("--distiller", choices=["agent", "llm"], default="agent")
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
    distill_fn = agent.distill if getattr(a, "distiller", "agent") == "agent" else loops.distill

    if a.cmd == "show":
        for e in j.playbook().entries.values():
            print(f"{e.taste.id}  {e.score:+d}  {e.taste.when} -> {e.taste.prefer}")
    elif a.cmd == "learn":
        eps = sorted(codex.episodes(), key=lambda e: e.id)[-a.n :]
        j.append(*loops.learn(eps, j.playbook(), ask, distill_fn))
        doc.sync(j)
        print(f"{len(j.playbook())} tastes")
    elif a.cmd == "sync":
        print(f"{len(doc.sync(j))} events")
    elif a.cmd == "watch":
        seen = {p.name for p in codex.ROOT.rglob("rollout-*.jsonl*")}
        while True:
            for path in sorted(codex.ROOT.rglob("rollout-*.jsonl*")):
                if path.name in seen or time.time() - path.stat().st_mtime < a.settle:
                    continue
                seen.add(path.name)
                ep = Episode(path.name.split(".")[0], tuple(codex.signals(path)))
                events = list(loops.learn([ep], j.playbook(), ask, distill_fn))
                j.append(*events)
                doc.sync(j)
                print(f"[{time.strftime('%H:%M:%S')}] {ep.id[-8:]} -> {len(events)} events, {len(j.playbook())} tastes", flush=True)
            time.sleep(a.interval)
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
