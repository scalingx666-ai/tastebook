"""Agentic distillation: a Freehand agent reads the trace, checks its evidence, writes events.

Same contract as loops.distill -- (episode, book, model) -> list[Event] -- but instead
of one chat call the agent works in a scratch dir with trace.txt + playbook.md and
writes events.json itself.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from string import Template

from .core import Episode, Event, Playbook
from .loops import _brief, _show, parse

FREEHAND = os.environ.get("TASTEBOOK_AGENT", str(Path.home() / ".local/bin/freehand"))
ARGS = [
    "--provider", os.environ.get("TASTEBOOK_AGENT_PROVIDER", "openai-chat"),
    "--api-base", os.environ.get("TASTEBOOK_AGENT_BASE", "https://ark.cn-beijing.volces.com/api/v3"),
    "--api-key-env", os.environ.get("TASTEBOOK_AGENT_KEY_ENV", "ark_apikey"),
    "--model", os.environ.get("TASTEBOOK_AGENT_MODEL", "deepseek-v4-1-flash-1214-261214"),
]

TASK = Template("""你是一本「研究品味手册」的编者。当前目录有两个文件：
- trace.txt   —— 一次 agent 执行的轨迹（每行一个 [kind] json）
- playbook.md —— 现在的品味手册（id | 分数 | 触发情境 | 偏好）

请按顺序做：
1. 读这两个文件。
2. 从 trace 中最多提炼 2 条能迁移到下次研究判断的条件式偏好（when / prefer / why）。
3. 每条都要回 trace 里核对：支持它的原文片段必须真的存在，写进 why。
4. 与 playbook.md 语义重复的不要新增，改为 vote（+1 / -1）；没有可提炼的就输出 []。
5. 把结果写进 events.json：JSON 数组，元素形如
   {"op":"add","taste":{"when":"…","prefer":"…","why":"…","origin":"EPISODE_ID"}}
   {"op":"vote","id":"<条目 id>","delta":1}
   {"op":"retire","id":"<条目 id>"}
只写 events.json，不要改别的文件，不要联网。完成后回答 DONE。

本次轨迹的 episode id：$eid
""")


def distill(episode: Episode, book: Playbook, model=None, timeout: int = 420) -> list[Event]:
    """Run the Freehand agent on one episode and read back the events it wrote."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "trace.txt").write_text(_show(episode), encoding="utf-8")
        (p / "playbook.md").write_text(_brief(book), encoding="utf-8")
        task = TASK.substitute(eid=episode.id)
        env = dict(os.environ)
        env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin:" + env.get("PATH", "")
        subprocess.run([FREEHAND, "-p", task, *ARGS], cwd=d, text=True, capture_output=True, timeout=timeout, env=env)
        out = p / "events.json"
        return parse(out.read_text(encoding="utf-8")) if out.exists() else []
