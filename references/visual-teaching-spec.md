# 可视化教学规范

仅在**生成 HTML 微课**时读取。**读者**：零基础 + ADHD 倾向学习者，考前冲刺。
**分工**：浏览器看可视化微课，终端完成 3–5 道实战通关题。

---

## 1. 核心原则
- **视觉优先**：能用谱图、结构式、流程图、对照表表达的，直接画出来，正文卡 ≤ 60 字。
- **语义化图标**：统一用模板内联的 Lucide SVG（`#i-lightbulb` / `#i-branch` / `#i-columns` / `#i-target` / `#i-help` / `#i-alert` / `#i-clock`），每屏 ≤ 3 个，零装饰性 emoji。
- **准确结构图**：分子识别、水解位点、官能团对比必须用 `KaikaiChem` 绘制准确键线式并高亮关键位点，配标注线（文字简式仅在表格内做辅助）。
- **准确谱图**：所有 IR / ¹H-NMR / ¹³C-NMR / DEPT / MS / UV 必须通过模板内置 `KaikaiPlot` 绘制（坐标轴方向已在代码中锁死，杜绝画反）。
- **教学逻辑**：严格按 **① 直觉 → ② 原理 → ③ 对照 → ④ 考点 → ⑤ 自测** 五块顺序组织，每屏只讲一个概念，总浏览时间 10–15 分钟。
- **完全离线自包含**：单 `.html` 文件，CSS/JS/图标全部内联，零 CDN、零外链图片，支持浅色与深色模式。

---

## 2. 固定五块结构

| 区块 | 作用 | 篇幅与硬约束 |
|---|---|---|
| 标题卡 | 科目 · 章节 · 考点编号 · 本轮目标 · `距考试 N 天` | 1 张顶卡 |
| ① 直觉 | 生活类比 / 一句大白话建立画面感 | 1 张卡，正文 ≤ 60 字 |
| ② 原理 | `KaikaiPlot` 谱图 / `KaikaiChem` 结构式 / `.flow` 机制图 + 分步 `[data-steps]` 或滑块 `[data-slider]` | 1–2 张图 + 至少 1 个动态交互 |
| ③ 对照 | `.compare` 并排对照，`.diff` 高亮差异点 | 1–2 组对照 |
| ④ 考点 | 「考什么 / 采分步骤 / 易错陷阱」（可配紧凑表格） | 1 张卡 + `.callout` |
| ⑤ 自测 | 2–3 道 `.quiz` 4 选 1 交互题，**每个选项必带专属 `data-why`**，点击即时判定且允许查看全部错因 | 2–3 题 |

页脚固定动作：`看完了 → 回终端输入「考我」，完成本轮 3–5 道实战通关题`。

---

## 3. 内置视觉引擎速查（在 `assets/lesson-template.html` 底部直接调用，省 70% Token）

### A. `KaikaiPlot` 谱图引擎
- **红外 IR**（左 `4000 → 右 400 cm⁻¹`，峰向下，标签自动置于峰尖下方防撞线）：
  ```js
  KaikaiPlot.ir('#ir', [
    { wn: 2980, depth: 46, width: 280, shape: 'acid-oh', label: '羧酸 O–H 2500–3300' },
    { wn: 1710, depth: 62, width: 24, shape: 'sharp', label: 'C=O 1710' }
  ], { source: '教学示意' }); // shape: 'sharp' | 'broad' | 'acid-oh'
  ```
- **¹H-NMR**（左大 → 右 `0 ppm`，支持 `s/d/t/q/dd/m/br` 裂分，自动含 TMS）：
  ```js
  KaikaiPlot.nmr1h('#nmr', [
    { ppm: 3.72, mult: 'q', j: 7, h: 2, label: '3.72 (q, 2H)' },
    { ppm: 1.25, mult: 't', j: 7, h: 3, label: '1.25 (t, 3H)' }
  ], { maxPpm: 6, source: '乙醇 ¹H-NMR · 教学示意' });
  ```
- **¹³C-NMR / DEPT-135**（左 `220 → 右 0 ppm`，`dept: true` 时 `CH3`/`CH` 向上、`CH2` 向下、`Cq` 标虚线）：
  ```js
  KaikaiPlot.nmr13c('#c13', [
    { ppm: 171, type: 'Cq', label: '171 C=O' },
    { ppm: 60, type: 'CH2', label: '60 OCH₂' },
    { ppm: 14, type: 'CH3', label: '14 CH₃' }
  ], { dept: true, source: '乙酸乙酯 DEPT-135 · 教学示意' });
  ```
- **质谱 MS**（`m/z` 递增，相对丰度 `0–100%`）：
  ```js
  KaikaiPlot.ms('#ms', [
    { mz: 136, rel: 45, label: 'M⁺ 136', highlight: true },
    { mz: 105, rel: 100, label: '基峰 105', highlight: true }
  ], { maxMz: 150, source: '教学示意' });
  ```
- **紫外 UV**（`λ nm` 递增，支持 `dashed: true` 叠加红移/蓝移对比）：
  ```js
  KaikaiPlot.uv('#uv', [
    { nm: 230, a: 0.75, width: 18, label: '基准 230nm' },
    { nm: 265, a: 1.0, width: 20, label: '共轭红移 265nm', dashed: true }
  ], { minNm: 200, maxNm: 340, source: '教学示意' });
  ```

### B. `KaikaiChem` 键线式结构引擎
- `var c = KaikaiChem.create('#svg-id', 380, 190);`
- `var r = c.benzene(160, 100);` — 标准正立六元苯环，顶点 `r[0]`(顶) 顺时针至 `r[5]`，每点自带外向角 `outDeg`。
- `c.ring(cx, cy, 5, { hetero: { 0: 'O' }, doubles: [1, 3] })` — 任意杂环/环烷烃。
- `c.sub(r[0], 'COOH')` 或链式连接：`var p = c.sub(r[1]); c.bondTo(p, -30, 'O', 2, { hl: true });`
- `c.chain(60, 110, 4)` — 标准 120° 锯齿碳链；支持键型 `1` / `2` / `3` / `'wedge'` / `'dash'` / `'hbond'`。
- `c.highlight(pt, 20, '酯键：易水解', 40, -34)` — 琥珀色虚线高亮圈 + 标注线。
- **画完自检**：核对分子式、每个碳/氧/氮价键数（C=4, N=3, O=2）、取代基邻/间/对位置。

---

## 4. 交付前硬校验（替代人工目测）
文件命名：`学习进度/lessons/YYYY-MM-DD-<科目>-<章节>.html`。
写完必须执行：
```bash
python scripts/kaikai.py validate 学习进度/lessons/<文件名>.html --open
```
出现 `PASS` 后再向终端输出 3 行要点 + 1 道热身题；出现 `FAIL` 必须先修复错误（外链、缺块、顺序错、缺少 `data-why`、缺视觉图、缺倒计时）。
