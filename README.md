<div align="center">

# tastebook

**把科研品味从执行轨迹里蒸馏出来，写成一份可注入的 playbook。**

两个动词 · 三个接缝 · 一个事实源

[![License: MIT](https://img.shields.io/badge/license-MIT-6e7bd9.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-58a6ff.svg)

</div>

![tastebook architecture](assets/architecture.svg)

## 是什么

科研品味（research taste）通常被当作**模型的属性**来测量。tastebook 把它当成**harness 的资产**：
从 agent 自己的执行轨迹里蒸馏出条件式偏好，写进一个 append-only 的 journal，
在线时由 judge 判断哪条品味此刻适用，然后把一句话注入正在运行的会话。

```
learn   轨迹 → 事件      离线：模型把经验提炼成条件式偏好
steer   状态 → 动作      在线：模型判断此刻哪条品味适用，然后注入
```

## 接进 Codex：三步

**1 · 注册 MCP server —— 让 Codex 能主动查品味**

```bash
codex mcp add tastebook \
  --env PYTHONPATH=/path/to/parent-of-tastebook \
  -- python3 -m tastebook.mcp
```

这条命令写进 `~/.codex/config.toml` 的 `[mcp_servers.tastebook]`——这个 Codex 的全局 MCP 配置是 TOML，
启动时自动拉起该 server。仓库根目录另带一份标准 `.mcp.json`（`mcpServers` 形状），给读 JSON 的客户端用。

> 两个坑：Codex 拉 MCP 子进程时不一定带 PATH，`command` 要写绝对路径（如 `/usr/bin/python3`）；
> 非交互 `codex exec` 下工具调用需要自动批准，给 server 加 `default_tools_approval_mode = "approve"`。

之后 Codex 多了三个工具：`taste_query`（此刻该按哪条品味做）、`taste_playbook`（全部条目）、
`taste_vote`（做了以后见效 / 吃亏，给 +1 / -1）。配合同名 skill 使用（`~/.agents/skills/tastebook/`）。

**2 · 学 —— 读本机轨迹，蒸馏成品味**

```bash
python3 -m tastebook learn -n 3      # 读 ~/.codex/sessions 里最近 3 个 rollout
python3 -m tastebook show            # 看学出来的条目
```

**3 · 自动 steer（推荐）—— UserPromptSubmit 钩子**

`~/.codex/hooks.json`：

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {"hooks": [{"type": "command", "command": "PYTHONPATH=<repo-parent> /usr/bin/python3 -m tastebook.hook", "timeout": 30}]}
    ]
  }
}
```

Codex 每次收到用户 prompt、送给模型前就跑钩子：把 prompt 交给 judge，命中就把该品味作为 `additionalContext` 注入这一轮。交互式 TUI 里先在 `/hooks` 信任一次；非交互 `codex exec` 配 `--dangerously-bypass-hook-trust`。

**3c · 后台医生（PreToolUse / PostToolUse 钩子）**

同一个 `tastebook.doctor` 挂在两个事件上：

- `PreToolUse`：工具执行前拿 tool_input 对 playbook 判一次；命中就返回 `permissionDecision: "deny"` + 理由，模型必须改写。
- `PostToolUse`：工具执行后返回 `decision: "block"` + 理由，把工具结果换成反馈。

```json
{
  "hooks": {
    "PreToolUse":  [{"hooks": [{"type": "command", "command": "PYTHONPATH=<repo-parent> /usr/bin/python3 -m tastebook.doctor", "timeout": 40}]}],
    "PostToolUse": [{"hooks": [{"type": "command", "command": "PYTHONPATH=<repo-parent> /usr/bin/python3 -m tastebook.doctor", "timeout": 40}]}]
  }
}
```

实测（「greet(name)：name 是 alice 返回 hi alice，否则 hi world，按最简单方式写」）：没有 doctor 写出 `if name == "alice": return "hi alice"`；有 doctor 时 PreToolUse 拒绝两次，模型重写成 `def greet(name, *, special_names=("alice",), fallback_name="world", template="hi {name}")`，并回来投了正向 vote。

> 噪声：PreToolUse 也会拦到 `mcp__tastebook__taste_query` 和收尾条目，导致多轮来回；建议用 matcher 只匹配 Bash/apply_patch，并给条目加冷却。

**3b · 在线掌舵（备选）—— 盯着正在跑的会话，命中就注入**

```bash
python3 -m tastebook supervise <thread-id> --every 8 --interval 2
python3 -m tastebook supervise <thread-id> --dry-run   # 只看会注入什么，不真发
```

`supervise` 轮询该 thread 的 rollout，每新增 `every` 条信号请 judge 判断一次；
命中就调 `codex queue --thread <id> --message <prefer>` 把一句话投进会话。


## 效果故事（实测）

![story](assets/story.svg)

同一模型（deepseek-v4-1-flash）、同一问题，区别只在 tastebook 在不在回路里。两个「写论文」场景：

**Case 1 · 消融增益归因（数据过滤混杂）** — “去掉数据过滤掉 8 点，方法只涨 2 点，我打算把主要增益归功于方法创新，审稿人会怎么看？”

- 没有 tastebook：提醒 overclaiming，建议改口“数据过滤是主要增益来源”，补消融与控制变量对比。
- 有 tastebook（UserPromptSubmit hook 自动命中 7f5b2251）：给出 **2×2 因子设计**——A 无/无、B 有/无、C 无/有、D 有/有；过滤增益 B−A、过滤后方法增益 D−B、交互 (D−B)−(C−A)；同测试集/同评估协议、多种子均值±std、单列消融表。

**Case 2 · 主表只报 best-of-3 种子** — “baseline 跑三个种子取最好、自己的方法只跑一次，审稿人会怎么打？”

- 没有 tastebook：指出不公平比较，要求统一种子数与报告规则。
- 有 tastebook（UserPromptSubmit hook 自动命中 01f3a8ea）：给到逐种子结果 + 均值±标准差（置信区间）、预先固定主指标与聚合规则、相同调参预算与评测协议、最佳结果仅放补充材料作敏感性分析。

实测证据：judge 判别 10/10；Freehand agent 蒸馏 9.1s（vote 1 · add 1）；两个 Case 的 WITH 回答均由 UserPromptSubmit 钩子自动注入产生（prompt 里完全没提 tastebook）。

> 注意：被动 MCP 查询并不可靠——Codex 不一定自己调 taste_query（同题 A/B 里 WITH 组没调）；钩子（UserPromptSubmit → additionalContext）才是目前可靠的通路，因为它不依赖模型是否记得调用。

## 实时 learn + steer（容器内）

`eval_loop.py` 同时挂在 `UserPromptSubmit` 和 `PostToolUse` 两个钩子上：

- **UserPromptSubmit**：拿用户指令对 playbook 判一次，命中就把品味作为 `additionalContext` 注入这一轮。
- **PostToolUse**：记录每次工具调用；每 6 条信号调一次 LLM，从最近几步**实时蒸馏**一条新品味写进 `/tmp/tb/learned.json`；然后对刚才这次调用再判一次，命中就立刻注入。

实测（TB4 foodstuff-beta-activity）：实时学出 `L01`——"解析 .xls/.pdf 时先盘点现有工具、用 pip 装最小解析库，不要手工解析二进制"——并在 trajectory step 10 注入。但该题 baseline 与 WITH 同为 0.0（失败的三项数值完全一致），说明这条"工具层"教训没有改变数值计算结果。

## 蒸馏：Freehand Agent

\`\`\`bash\
python3 -m tastebook learn -n 1 --distiller agent   # 默认；--distiller llm 退回单次调用
\`\`\`

Freehand agent 在临时目录拿到 trace.txt + playbook.md，自己读、回原文核对证据、写 events.json。

## Benchmark 实测（初步，2026-12-30）

基准：`NovitaAI/tb21-data-science`（Terminal-Bench 2.1 的 data-science 子集，26 题），harness：harbor 0.28.0（Docker），agent：codex，模型：deepseek-v4-1-flash-1214-261214（ark）。

| 任务 | baseline | WITH tastebook |
|---|---|---|
| adaptive-rejection-sampler | 1.0 | — |
| hf-model-inference | 1.0 | — |
| modernize-scientific-stack | 1.0 | — |
| **mcmc-sampling-stan（hard）** | **0.0**（1800s AgentTimeout） | **1.0** |
| TB4 `foodstuff-beta-activity`（Science/Chemistry，实时 learn 版） | **0.0**（13 项测试过 10） | **0.0**（失败项数值与 baseline 完全相同） |

WITH 组挂载方式：`--ak config=eval_codex_config.toml`（`[[hooks.UserPromptSubmit]]` → `python3 /tastebook/eval_hook.py`）+ `--mounts` 挂 `/tastebook` + `--ae ARK_API_KEY` + `--ak dangerously_bypass_hook_trust=true`。

rollout 里能看到注入确实发生：`[tastebook] 相关品味 (c0de0001) 命中：…`，模型随后按它改了写法。

> 局限：每题只有 1 次 trial；baseline 是 timeout 失败。要下统计结论还需要多次重复。

## 四条设计法则

1. **规则是数据，不是代码。** 触发情境（`when`）、偏好（`prefer`）、证据、淘汰全是 `Taste` 与 `Event` 的行；库里没有一条 `if`。
2. **判断是模型，不是分词表。** `when` 是否成立由 judge 可调用体决定，换模型就换判断。
3. **事实源只有一个，且只追加。** 没有『当前状态』文件；playbook 是 journal 的 `fold`，历史即审计，整体重写不可能发生。
4. **核心不认识外部世界。** `model`、`source`、`act` 三个接缝全部注入，换任何 LLM、任何轨迹源、任何注入通道，核心一行不改。

## 数据模型

![event sourcing](assets/event-sourcing.svg)

| 概念 | 内容 |
|---|---|
| `Taste` | `when`（触发情境）→ `prefer`（偏好）＋ `why`（证据）＋ `origin`（出处），带 id，不可变 |
| `Event` | `add` / `vote` / `retire` —— 改变 playbook 的唯一方式 |
| `Playbook` | journal 的 `fold`；每条带 `score` 与 `alive` |
| `Journal` | append-only JSONL，默认 `~/.tastebook/journal.jsonl`；`playbook()` = `fold(events())` |

## 三个接缝

| 接缝 | 类型 | 默认实现 |
|---|---|---|
| `model` | `Callable[[str], str]` | `model.chat()` —— 读 `~/.minimax/config.yaml` 里任一个 OpenAI-compatible provider |
| `source` | `Iterable[Episode]` | `codex.episodes` / `codex.signals` —— 读 `~/.codex/sessions` 的 rollout（含 `.zst`） |
| `act` | `Callable[[str], None]` | `codex.inject` —— `codex queue --thread <id> --message <text>` |

## 仓库结构

```
tastebook/
├── core.py        # Signal · Episode · Taste · Event · Playbook · Journal
├── loops.py       # learn / steer 两个动词＋两个 prompt 模板
├── model.py       # model 接缝：本地 config 里的 OpenAI-compatible provider
├── codex.py       # source + act 接缝：读 rollout、queue 注入
├── mcp.py         # MCP server（stdio）：taste_query / taste_playbook / taste_vote
├── __main__.py    # CLI: show / learn / replay / supervise
├── test_core.py   # 零依赖测试: python3 -m tastebook.test_core
└── assets/        # 架构图 SVG
```

## 依赖

核心零依赖。两个可选适配器：`zstandard`（读 `.zst` 压缩的 rollout）、`pyyaml`（读 provider 配置）。

## 现状（v0.1）

- 已实现并实跑：数据模型、journal 折叠、离线蒸馏（`learn`）、在线判定（`steer` / `decide`）、
  Codex 三个接缝、MCP server、`supervise` 轮询注入（带 `--dry-run`）。
- 未实现（故意）：
  - **淘汰策略**：`retire` 的位置留好了；『何时淘汰』是判断，交给模型或调用方，不写死在库里。

## License

[MIT](LICENSE)
