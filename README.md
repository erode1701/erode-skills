<div align="center">

# 🧰 Erode Skills

#### 我自己日常在用的一些 AI Skill，开源沉淀在这里

[![License](https://img.shields.io/badge/License-MIT-3B82F6?style=for-the-badge)](./LICENSE)
[![Skills](https://img.shields.io/badge/Skills-1-10B981?style=for-the-badge)](#-skills)
[![AgentSkills](https://img.shields.io/badge/AgentSkills-Standard-8B5CF6?style=for-the-badge)](https://agentskills.io)

![Claude Code](https://img.shields.io/badge/Claude_Code-Skill-D97706?style=flat-square)
![Codex](https://img.shields.io/badge/Codex-Skill-10B981?style=flat-square)
![DeepSeek Harness](https://img.shields.io/badge/DeepSeek_Harness-Skill-2563EB?style=flat-square)
![Antigravity](https://img.shields.io/badge/Antigravity-Skill-7C3AED?style=flat-square)

</div>

遵循 [Agent Skills](https://agentskills.io) 开放标准，全中文、零第三方依赖。Claude Code、Codex、DeepSeek Harness、Antigravity、Gemini CLI 等支持该标准的 Agent 都能直接装来用。

---

## 📋 目录

| 名字 | 命令 | 一句话 | 说明 |
|---|---|---|---|
| 🏛️ [**mentor（私人导师团）**](#-mentor私人导师团) | `/mentor` | 召唤 58 位跨时代、跨阶层导师（含未来自己），基于四象限人生坐标系与本地长期记忆，给你圆桌碰撞与每日一信 | [详细说明](./mentor/README.md) |

---

## 📦 安装方式

### 一句话自动安装

在 Claude Code、Codex、DeepSeek Harness、Antigravity 里直接说：

```text
帮我安装这个 skill：https://github.com/erode1701/erode-skills/tree/main/mentor
```

> 请保留整个 `mentor/` 文件夹（内含导师语料、关键词库与轻量脚本），不要只复制单个 `SKILL.md`。

### 手动安装

克隆仓库后，把 `mentor/` 复制到对应 Agent 的 skills 目录：

| 工具 | 全局可用 | 仅当前项目可用 |
|---|---|---|
| Claude Code | `~/.claude/skills/mentor/` | `.claude/skills/mentor/` |
| DeepSeek Harness | `~/.dsh/skills/mentor/` | `.dsh/skills/mentor/` |
| Codex / Gemini CLI / 通用标准 | `~/.agents/skills/mentor/` | `.agents/skills/mentor/` |
| Antigravity | `~/.gemini/config/skills/mentor/` | `.agents/skills/mentor/` |

### 插件市场安装（Claude Code / Codex）

```text
# Claude Code
/plugin marketplace add erode1701/erode-skills
/plugin install erode-skills@erode-skills
```

```bash
# Codex
codex plugin marketplace add erode1701/erode-skills
codex plugin add erode-skills@erode-skills
```

---

## ✨ Skills

<a id="-skills"></a>

<table>
<tr><td>

### 🏛️ mentor（私人导师团）

> *"普通 AI 总是给你四平八稳的正确答案；`/mentor` 让跨时代、跨阶层的真实视角在你面前碰撞，还记得你一路走来的困惑与成长。"*

内置 **58 位跨时代导师**（历史哲人 / 现代实践者 / 普通百姓 / 未来自己）与 **60 个四象限人生关键词**，支持三层本地 Markdown 记忆（存在 `~/.mentor-council/`，可直接用 Obsidian 打开）。

**常用命令**

- `/mentor 想辞职做独立产品但怕现金流断掉` —— 3 位跨阶层导师圆桌碰撞 + 48 小时微行动
- `/mentor daily` —— 照顾盲区象限的一封今日导师长信
- `/mentor 苏轼 最近好焦虑` / `/mentor 10年后的自己` —— 1v1 沉浸深聊
- `/mentor reflect` —— 复盘高频困惑、四象限盲区与最共鸣的导师

→ [SKILL.md](./mentor/SKILL.md) · [详细说明](./mentor/README.md) · [记忆协议](./mentor/references/memory-protocol.md)

</td></tr>
</table>

---

## 📄 License

[MIT License](./LICENSE)
