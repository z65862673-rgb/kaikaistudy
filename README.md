# kaikaiStudy — 可视化学习教练（Agent Skill）

把一门课拆成考点 → 用**离线信息图式交互 HTML 微课**讲透 → 在对话里**真题实战批改** → 把掌握度和错题**落盘**。
默认冲刺科目：**药剂学**、**波谱解析**（本期考期 `2027-01-05`、`2027-01-07`，可自定义任意课程）。

面向零基础 + ADHD 学习者：一次锁定 1 个微目标（15–25 分钟，≤ 3 考点），视觉先于文字，直觉先于原理，严格 3 回合节奏省注意力也省额度。

## 核心可靠性设计
- **内置离线可视化引擎**：`assets/lesson-template.html` 自带 `KaikaiPlot`（IR / ¹H-NMR / ¹³C-NMR / DEPT-135 / MS / UV，坐标轴方向代码锁死防画反）与 `KaikaiChem`（标准 120° 苯环/碳链/楔形键/官能团高亮），拒绝手算 SVG 幻觉，单课输出 Token 节省约 70%。
- **零依赖确定性工具 `scripts/kaikai.py`**：
  - `status`：精确计算跨年倒计时、到期错题/二次确认复现、考前冲刺容量预警与本轮推荐目标。
  - `scan` / `extract`：纯 Python 标准库提取 `.docx` / `.pptx` / `.md`（自动兼容 PDF 文本提取并识别扫描版 PDF），按章按页惰性精读，杜绝吞整本教材烧爆额度。
  - `validate --open`：交付前自动执行 10 项硬校验（五块顺序、零 CDN 外链、逐项错因、视觉组件、倒计时、字数预警），通过后跨平台打开浏览器（macOS / Windows / Linux）。
- **冲刺自适应排期与防虚标掌握度**：距考 ≤ 7 天自动切换冲刺模式（100% 优先锁死 `★★★` 核心考点，所有复现日封顶 `考期 - 1 天`）；以 `连对次数` 跨轮确认掌握，防止同轮回声虚标。

## 安装（Codex / Claude Code / Antigravity 通用）

```bash
# Codex (macOS / Linux)
git clone https://github.com/z65862673-rgb/kaikaistudy.git ~/.codex/skills/kaikaistudy

# Windows (PowerShell)
git clone https://github.com/z65862673-rgb/kaikaistudy.git "$HOME\.codex\skills\kaikaistudy"
```

装好后在对话里说 **「开始复习」** 即可进入流程（也支持「继续学」「讲一下第13章」「考考我」「全真模考」「看进度」）。

## 目录结构

```
kaikaistudy/
├── SKILL.md                         # 主流程：模式路由 / 首次开课 / 3回合循环 / 模考与刷题
├── agents/openai.yaml               # Codex UI 元数据
├── scripts/kaikai.py                # 查盘倒计时 / 轻量扫资料 / 单章提取 / HTML 校验与打开
├── references/
│   ├── visual-teaching-spec.md      # 可视化教学规范 + KaikaiPlot/KaikaiChem API 速查
│   ├── subjects.md                  # 药剂学 / 波谱解析 默认骨架 + 高频公式与易错陷阱锚点
│   └── progress-files.md            # 学习进度/ 文件格式与掌握度状态机
├── assets/lesson-template.html      # 离线微课模板（内置 KaikaiPlot + KaikaiChem）
└── examples/demo-lesson.html        # 达标示例：乙酸 vs 乙酸乙酯结构式 + 红外光谱
```

[![Powered by Alma](https://alma.now/badge.svg)](https://alma.now)
