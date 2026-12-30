#!/usr/bin/env python3
"""Real-time taste loop inside the eval container.

UserPromptSubmit: judge the prompt against the (growing) playbook and inject.
PostToolUse: log the tool call; every 6 signals distill a new taste from the recent
trace into /tmp/tb/learned.json; then judge this tool call and inject on hit.
"""
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = os.path.join(HERE, "eval_playbook.json")
STATE = "/tmp/tb"
LOG = os.path.join(STATE, "events.jsonl")
LEARNED = os.path.join(STATE, "learned.json")


def chat(prompt, max_tokens=2048):
    base = (os.environ.get("OPENAI_BASE_URL") or "https://ark.cn-beijing.volces.com/api/v3").rstrip("/")
    key = os.environ.get("OPENAI_API_KEY") or os.environ.get("ARK_API_KEY") or ""
    model = os.environ.get("TASTEBOOK_MODEL", "deepseek-v4-1-flash-1214-261214")
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens, "temperature": 0}
    req = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)["choices"][0]["message"]["content"] or ""


def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return default


def main():
    os.makedirs(STATE, exist_ok=True)
    try:
        ev = json.loads(sys.stdin.read() or "{}")
    except Exception:
        return
    hook = ev.get("hook_event_name", "")
    rec = {"h": hook, "t": round(time.time(), 1)}
    if hook == "UserPromptSubmit":
        rec["prompt"] = (ev.get("prompt") or "")[:2000]
    else:
        rec["tool"] = ev.get("tool_name", "")
        rec["input"] = json.dumps(ev.get("tool_input") or {}, ensure_ascii=False)[:1500]
        rec["resp"] = str(ev.get("tool_response") or "")[:800]
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    learned = load(LEARNED, [])
    playbook = load(FROZEN, []) + learned

    def judge(text):
        if not playbook:
            return None
        lines = "\n".join(f"{t['id']} | {t['when']} | {t['prefer']}" for t in playbook)
        ans = chat("当前情境：\n" + text + "\n\n可用品味（id | 触发情境 | 偏好）：\n" + lines +
                   "\n\n只回答一个条目 id：此刻哪一条品味适用；都不适用就回答 -。").strip()
        return next((t for t in playbook if t["id"] == ans), None)

    if hook == "UserPromptSubmit":
        hit = judge(ev.get("prompt") or "")
        if hit:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                              "additionalContext": f"[tastebook] 相关品味 ({hit['id']}) 命中：{hit['when']} → {hit['prefer']}"}}, ensure_ascii=False))
        return

    lines_n = sum(1 for _ in open(LOG))
    if lines_n % 6 == 0:
        tail = [json.loads(l) for l in open(LOG).read().splitlines()[-8:]]
        tracetext = "\n".join(
            f"[{r.get('h')}] {r.get('tool','')} {r.get('input','')[:300]} -> {r.get('resp','')[:300]}" for r in tail)
        lines = "\n".join(f"{t['id']} | {t['when']} | {t['prefer']}" for t in playbook)
        try:
            reply = chat("你在看一个编程 agent 最近几步的工具调用。请提炼至多 1 条可迁移到下次的品味（条件式教训）。\n"
                         "输出 JSON：{\"when\":\"…\",\"prefer\":\"…\"}；没有可提炼的输出 null。\n"
                         "已有品味：\n" + lines + "\n\n最近几步：\n" + tracetext)
            i, j = reply.find("{"), reply.rfind("}")
            if i >= 0 and j > i:
                t = json.loads(reply[i:j + 1])
                if t.get("when") and t.get("prefer") and not any(t["prefer"] in x["prefer"] for x in learned):
                    learned.append({"id": "L%02d" % (len(learned) + 1), "when": t["when"], "prefer": t["prefer"]})
                    json.dump(learned, open(LEARNED, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                    with open(os.path.join(STATE, "learn.log"), "a", encoding="utf-8") as f:
                        f.write(json.dumps(t, ensure_ascii=False) + "\n")
        except Exception:
            pass

    hit = judge(rec.get("input", ""))
    if hit:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                          "additionalContext": f"[tastebook] 相关品味 ({hit['id']})：{hit['prefer']}"}}, ensure_ascii=False))


main()
