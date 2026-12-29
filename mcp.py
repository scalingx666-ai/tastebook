"""MCP server (stdio): the playbook, exposed to Codex as tools.

    codex mcp add tastebook --env PYTHONPATH=<repo> -- python3 -m tastebook.mcp

Tools: taste_query · taste_playbook · taste_vote
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from . import doc, loops, model
from .core import Event, Journal, Signal

JOURNAL = Path(os.environ.get("TASTEBOOK_JOURNAL", str(Path.home() / ".tastebook" / "journal.jsonl")))

TOOLS = [
    {
        "name": "taste_query",
        "description": "Given the current situation (recent steps, what you are about to decide), "
        "return the one research-taste entry that applies, or 'none'.",
        "inputSchema": {"type": "object", "properties": {"state": {"type": "string"}}, "required": ["state"]},
    },
    {
        "name": "taste_playbook",
        "description": "List all live taste entries (id, score, when, prefer).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "taste_vote",
        "description": "Vote on a taste after seeing whether following it helped (+1) or hurt (-1).",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}, "delta": {"type": "integer"}},
            "required": ["id", "delta"],
        },
    },
]


def call(name: str, args: dict) -> str:
    j = Journal(JOURNAL)
    doc.sync(j)
    book = j.playbook()
    if name == "taste_playbook":
        rows = [f"{e.taste.id} {e.score:+d} {e.taste.when} -> {e.taste.prefer}" for e in book.entries.values() if e.alive]
        return "\n".join(rows) or "(empty)"
    if name == "taste_vote":
        j.append(Event("vote", id=args["id"], delta=int(args["delta"])))
        doc.sync(j)
        return "ok"
    if name == "taste_query":
        hit = loops.decide([Signal("state", str(args.get("state", "")))], book, model.chat())
        return f"{hit.id} | {hit.prefer} | {hit.why}" if hit else "none"
    raise ValueError(name)


def handle(req: dict) -> dict | None:
    rid, method = req.get("id"), req.get("method")
    if method == "initialize":
        return _reply(rid, {
            "protocolVersion": req.get("params", {}).get("protocolVersion", "2024-11-05"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "tastebook", "version": "0.1.0"},
        })
    if method == "tools/list":
        return _reply(rid, {"tools": TOOLS})
    if method == "tools/call":
        p = req.get("params", {})
        try:
            return _reply(rid, {"content": [{"type": "text", "text": call(p["name"], p.get("arguments") or {})}], "isError": False})
        except Exception as e:
            return _reply(rid, {"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True})
    if rid is None:
        return None
    return _reply(rid, error={"code": -32601, "message": f"unknown method: {method}"})


def _reply(rid, result=None, error=None) -> dict:
    return {"jsonrpc": "2.0", "id": rid, **(({"error": error}) if error else {"result": result})}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
