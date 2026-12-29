<div align="center">

# tastebook

**把科研品味从执行轨迹里蒸馏出来，写成一份可注入的 playbook。**

两个动词 · 三个接缝 · 一个事实源

[![License: MIT](https://img.shields.io/badge/license-MIT-6e7bd9.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-58a6ff.svg)
![dependencies](https://img.shields.io/badge/dependencies-none-3fb950.svg)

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
| `Journal` | append-only JSONL；`playbook()` = `fold(events())` |

## 三个接缝

| 接缝 | 类型 | Codex 适配 |
|---|---|---|
| `model` | `Callable[[str], str]` | `codex.ask` → `codex exec --ephemeral` |
| `source` | `Iterable[Episode]` | `codex.episodes` → `~/.codex/sessions` 的 rollout |
| `act` | `Callable[[str], None]` | `codex.inject` → `codex queue --thread <id> --message <text>` |

## 30 秒上手

```bash
python3 -m tastebook --journal tastes.jsonl show
python3 -m tastebook --journal tastes.jsonl learn -n 3      # 读最近 3 个 rollout 让 Codex 蒸馏
python3 -m tastebook --journal tastes.jsonl replay <episode>  # 重放一段轨迹，看会触发哪条品味
```

纯标准库，零依赖。读 `.zst` 压缩的 rollout 需要 `zstandard`（可选导入，缺了会明确报错）。

## 仓库结构

```
tastebook/
├── core.py        # Signal · Episode · Taste · Event · Playbook · Journal —— 133 行
├── loops.py       # learn / steer 两个动词＋两个 prompt 模板 —— 110 行
├── codex.py       # 三个接缝的 Codex 实现 —— 67 行
├── __main__.py    # CLI: show / learn / replay
├── test_core.py   # 零依赖测试: python3 -m tastebook.test_core
└── assets/        # 架构图 SVG
```

## 现状（v0.1）

- 已实现：数据模型、journal 折叠、离线蒸馏、在线判定（`steer`）、Codex 三个接缝、CLI。
- 未实现（故意）：
  - **在线 tail**：Codex rollout 是 zstd 压缩流，增量尾读要另找实时源；确定后加一个 `source` 即可，核心不动。
  - **淘汰策略**：`retire` 的位置留好了；『何时淘汰』是判断，交给模型或调用方，不写死在库里。

## License

[MIT](LICENSE)
