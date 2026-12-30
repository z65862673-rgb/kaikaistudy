# kaikaiStudy — 可视化学习教练（Codex Skill）

给 Codex 用的学习 skill：把一门课拆成考点 → 用**信息图式交互 HTML 微课**讲 → 在对话里**出题批改** → 把错题和掌握度**落盘**。
默认科目：**药剂学**、**波谱解析**；本期考期 2027-01-05、2027-01-07。

面向零基础 + ADHD 学习者：一次一个微目标（15–25 分钟），图形先于文字，直觉先于原理，讲完必考。

## 安装（macOS · Codex）

```bash
git clone https://github.com/z65862673-rgb/kaikaistudy.git ~/.codex/skills/kaikaistudy
```

或者直接让你的 Codex 装：

> 把 https://github.com/z65862673-rgb/kaikaistudy 克隆到 `~/.codex/skills/kaikaistudy`，确认 `SKILL.md` 已被识别。

装好后在 Codex 里说 **「开始复习」** 就会进入流程。

## 第一次用会问什么

1. 进度文件放哪（默认 `./学习进度/`）
2. 1/5 和 1/7 分别考哪门
3. 资料（教材 / 考纲 / PPT / 往年题）放在哪个文件夹

然后自动生成：考点清单、每日计划（倒排到考期）、掌握度表、错题本。

## 触发语

「开始复习」「继续学」「学药剂学」「学波谱解析」「考考我」「出题」「讲一下 ×× 章」

## 目录

```
kaikaistudy/
├── SKILL.md                         # 主流程：首次开课 / 每轮学习循环 / 出题规则
├── agents/openai.yaml               # Codex UI 元数据
├── references/
│   ├── visual-teaching-spec.md      # 可视化教学规范（HTML 微课怎么写）
│   ├── subjects.md                  # 药剂学 / 波谱解析 默认章节骨架 + 高频考点
│   └── progress-files.md            # 学习进度/ 下各文件格式
├── assets/lesson-template.html      # 微课 HTML 模板（自包含、离线可用）
└── examples/demo-lesson.html        # 达标示例：红外光谱三个区
```

## 学习进度/

```
学习进度/
├── 科目配置.md    ├── 考点清单.md    ├── 错题本.md      └── lessons/   # HTML 微课
├── 资料索引.md    ├── 掌握度.md      └── 每日计划.md
```

每轮开课先读、结束前写回——换一天也能从上次停下的地方接着学。

[![Powered by Alma](https://alma.now/badge.svg)](https://alma.now)
