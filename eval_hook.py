#!/usr/bin/env python3
"""Container-side tastebook hook (stdlib only).

Codex runs this on UserPromptSubmit with the event JSON on stdin.
We ask the model which taste applies to the prompt and inject it as additionalContext.
"""
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PLAYBOOK = os.path.join(HERE, "eval_playbook.json")


def chat(prompt):
    base = (os.environ.get("OPENAI_BASE_URL") or "https://ark.cn-beijing.volces.com/api/v3").rstrip("/")
    key = os.environ.get("OPENAI_API_KEY") or os.environ.get("ARK_API_KEY") or ""
    model = os.environ.get("TASTEBOOK_MODEL", "deepseek-v4-1-flash-1214-261214")
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": 2048, "temperature": 0}
    req = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def main():
    try:
        ev = json.loads(sys.stdin.read() or "{}")
    except Exception:
        return
    prompt = ev.get("prompt") or ""
    if not prompt.strip():
        return
    try:
        tastes = json.load(open(PLAYBOOK, encoding="utf-8"))
    except Exception:
        return
    lines = "\n".join(f"{t['id']} | {t['when']} | {t['prefer']}" for t in tastes)
    ask = (
        "当前情境（编程 agent 收到的用户指令）：\n" + prompt +
        "\n\n可用品味（id | 触发情境 | 偏好）：\n" + lines +
        "\n\n只回答一个条目 id：此刻哪一条品味适用；都不适用就回答 -。"
    )
    try:
        ans = chat(ask).strip()
    except Exception:
        return
    if os.environ.get("TASTEBOOK_DEBUG"):
        sys.stderr.write("ANS=" + repr(ans[:200]) + "\n")
    hit = next((t for t in tastes if t["id"] == ans), None)
    if hit:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": f"[tastebook] 相关品味 ({hit['id']}) 命中：{hit['when']} → {hit['prefer']}"}}, ensure_ascii=False))


main()
