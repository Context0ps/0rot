# 0(rot)

**[English](README.md) | [简体中文](README.zh-CN.md)**

> 欢迎母语为中文的贡献者指正译文。发现问题请开 issue 或 PR；保持与英文版 README 同步。

<p align="center">
  <img src="docs/assets/logo-0rot-mono-wide.svg" alt="0(rot)" width="520"/>
</p>

[![CI](https://github.com/Context0ps/0rot/actions/workflows/ci.yml/badge.svg)](https://github.com/Context0ps/0rot/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

**一个纯 Python 的内存沙箱：把工作状态从对话记录移到经过校验的本地 SQLite 草稿本中，从而保持 agent 提示词有界。**

<!-- DEMO VIDEO: embed here -->

![0(rot) quickstart demo](docs/demo/quickstart.gif)

<sub>无模型快速演示：adapter 轮次 → 旧 transcript 被丢弃 → 从账本读取事实 → 回执保持平坦。可用 `vhs docs/demo/quickstart.tape` 重新录制。</sub>

## 为什么用 0(rot)

- 📌 **固定的两条消息帧。** 每次组装的 payload 是系统指令 + 本轮增量——不会把先前的聊天字符串重新注入。
- 🗂️ **经过校验的草稿本。** 持久化 JSON 状态保存在 SQLite 中，按点分路径做 diff，不可变路径失败即拒绝。
- 🧾 **每轮回执。** 每次组装都带有消息数、token 估算、草稿本大小与上限状态。
- 🔄 **真正的回滚。** 版本只追加；`rollback(n)` 移动会话头，不删除历史。
- 📏 **诚实的测量。** 离线演示证明的是提示词 token 的*形态*（`characters/4`）；并不宣称能降低账单。

## 快速开始（约 60 秒）

需要 Python 3.10+。不发起模型调用：

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m unittest discover -s tests -p "test_*.py"
python docs/demo/quickstart_demo.py
```

常用 CLI：

```bash
zerorot --show-state --session demo --data-dir .zerorot
zerorot --audit --session demo --data-dir .zerorot
```

## 工作原理

```text
this turn's delta ──► 2-message payload ──► your model
                         ▲
                         │ scratchpad head + ceilings
                    SQLite ledger (versions + audit)
```

硬擦除让对话历史留在提示词之外。草稿本保存工作集。详见：[docs/how-it-works.md](docs/how-it-works.md)。

## 集成

面向 **LangChain**、**Claude** 与 **Pi** 的即插即用适配器会拦截不断增长的 transcript，并暴露 `query_fact`。见
[docs/integrations.md](docs/integrations.md)。

## 测过什么

离线测试与演示证明：payload 始终为 **2 条消息**，先前轮次文本不会回来，且在 append-only 历史线性增长时，harness 的 token 估算保持有界。Token 使用 `len(text) / 4`——这是形态，不是厂商账单。

一次录制的 50 步合成循环：末轮 harness **850** vs append-only **32,981** 估算 token；累计重发面积 **47,207** vs **842,375**。
注意事项与完整声明表见：
[docs/whats-measured.md](docs/whats-measured.md)。

## 文档

- [How it works](docs/how-it-works.md) · [What's measured](docs/whats-measured.md) · [Benefits](docs/benefits.md)
- [Integrations](docs/integrations.md) · [Roadmap](docs/roadmap.md) · [Pre-release audit](docs/pre-release-audit.md)
- [Changelog](CHANGELOG.md) · System prompt: [`ZEROROT_SYSTEM_INSTRUCTION.md`](ZEROROT_SYSTEM_INSTRUCTION.md)

## 路线图

继续把离线声明测试作为默认路径；加强 drop-in 拦截的易用性；扩展集成示例；在可选开关后提供 tokenizer。见 [docs/roadmap.md](docs/roadmap.md)。

## 参与贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。运行
`python -m unittest discover -s tests -p 'test_*.py'`。

## 许可证

基于 [Apache License, Version 2.0](LICENSE) 授权。见 [NOTICE](NOTICE)。
