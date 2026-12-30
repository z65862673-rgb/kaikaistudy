#!/usr/bin/env python3
"""kaikaiStudy deterministic helper CLI (Python 3.8+ stdlib, zero required pip deps).

Subcommands:
  status    Read 学习进度/ and report exact exam countdowns, due reviews, cram capacity, and next target.
  scan      Lightweight index of study materials folder (DOCX/PPTX via stdlib, PDF TOC/preview, MD/TXT).
  extract   On-demand chapter/page/slide text extraction with hard char cap to protect agent quota.
  validate  10-point offline & pedagogy QA check on generated micro-lesson HTML (with optional --open).
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass


# ---------------------------------------------------------------------------
# DOCX / PPTX / PDF / Text lightweight extraction
# ---------------------------------------------------------------------------

def _extract_docx(path: Path) -> Tuple[List[str], str]:
    """Extract headings and body text from .docx using stdlib zipfile + XML."""
    headings: List[str] = []
    paragraphs: List[str] = []
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(path) as zf:
        if "word/document.xml" not in zf.namelist():
            return [], ""
        root = ET.fromstring(zf.read("word/document.xml"))
        for p in root.findall(".//w:p", ns):
            texts = [t.text for t in p.findall(".//w:t", ns) if t.text]
            line = "".join(texts).strip()
            if not line:
                continue
            p_style = p.find("./w:pPr/w:pStyle", ns)
            style_val = p_style.attrib.get(f"{{{ns['w']}}}val", "") if p_style is not None else ""
            if re.search(r"(Heading|标题|TOC|[1-4]$)", style_val, re.I) or re.match(
                r"^(第[一二三四五六七八九十百\d]+[章节篇]|[一二三四五六七八九十]+[、.．]|\d+\.\d+\s)",
                line,
            ):
                if len(line) <= 80:
                    headings.append(line)
            paragraphs.append(line)
    return headings, "\n".join(paragraphs)


def _slide_sort_key(name: str) -> int:
    m = re.search(r"slide(\d+)\.xml$", name)
    return int(m.group(1)) if m else 0


def _extract_pptx(path: Path, slide_range: Optional[Tuple[int, int]] = None) -> Tuple[int, List[str], str]:
    """Extract slide count, first lines per slide, and slide text using stdlib."""
    ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
    titles: List[str] = []
    chunks: List[str] = []
    with zipfile.ZipFile(path) as zf:
        slides = sorted(
            [n for n in zf.namelist() if re.match(r"^ppt/slides/slide\d+\.xml$", n)],
            key=_slide_sort_key,
        )
        total = len(slides)
        for idx, sname in enumerate(slides, start=1):
            if slide_range and not (slide_range[0] <= idx <= slide_range[1]):
                continue
            root = ET.fromstring(zf.read(sname))
            lines: List[str] = []
            for p in root.findall(".//a:p", ns):
                t = "".join(node.text for node in p.findall(".//a:t", ns) if node.text).strip()
                if t:
                    lines.append(t)
            if lines:
                titles.append(f"P{idx}: {lines[0][:60]}")
                chunks.append(f"--- [Slide {idx}/{total}] ---\n" + "\n".join(lines))
    return total, titles, "\n\n".join(chunks)


def _extract_pdf(
    path: Path, page_range: Optional[Tuple[int, int]] = None, preview_pages: int = 5
) -> Tuple[int, str, str]:
    """Try pypdf, pymupdf (fitz), pdfplumber, or pdftotext CLI. Detect scanned PDFs."""
    start_p = page_range[0] if page_range else 1
    end_p = page_range[1] if page_range else preview_pages

    # 1. pypdf
    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(str(path))
        total = len(reader.pages)
        hi = min(total, end_p)
        out: List[str] = []
        chars = 0
        for pno in range(max(1, start_p), hi + 1):
            txt = (reader.pages[pno - 1].extract_text() or "").strip()
            chars += len(txt)
            out.append(f"--- [Page {pno}/{total}] ---\n{txt}")
        status = "SCANNED_OR_IMAGE_PDF" if total > 0 and chars < 30 else "OK (pypdf)"
        return total, status, "\n\n".join(out)
    except ImportError:
        pass
    except Exception as exc:
        return 0, f"PDF_ERROR ({exc})", ""

    # 2. PyMuPDF (fitz)
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(path))
        total = len(doc)
        hi = min(total, end_p)
        out = []
        chars = 0
        for pno in range(max(1, start_p), hi + 1):
            txt = doc[pno - 1].get_text("text").strip()
            chars += len(txt)
            out.append(f"--- [Page {pno}/{total}] ---\n{txt}")
        status = "SCANNED_OR_IMAGE_PDF" if total > 0 and chars < 30 else "OK (pymupdf)"
        return total, status, "\n\n".join(out)
    except ImportError:
        pass
    except Exception as exc:
        return 0, f"PDF_ERROR ({exc})", ""

    # 3. pdftotext CLI
    try:
        proc = subprocess.run(
            ["pdftotext", "-f", str(start_p), "-l", str(end_p), str(path), "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        if proc.returncode == 0:
            txt = proc.stdout.strip()
            status = "SCANNED_OR_IMAGE_PDF" if len(txt) < 30 else "OK (pdftotext)"
            return -1, status, txt
    except Exception:
        pass

    return -1, "NO_PDF_PARSER (可用 read_file 分页读或安装 pypdf)", ""


def _parse_range(spec: Optional[str]) -> Optional[Tuple[int, int]]:
    if not spec:
        return None
    m = re.match(r"^(\d+)(?:-(\d+))?$", spec.strip())
    if not m:
        raise ValueError(f"范围格式应为 N 或 N-M，收到: {spec}")
    lo = int(m.group(1))
    hi = int(m.group(2)) if m.group(2) else lo
    return (min(lo, hi), max(lo, hi))


def cmd_scan(args: argparse.Namespace) -> int:
    root = Path(args.dir).expanduser().resolve()
    if not root.exists():
        print(f"错误：目录不存在 -> {root}", file=sys.stderr)
        return 1

    supported = {".pdf", ".docx", ".pptx", ".md", ".txt", ".doc", ".ppt", ".png", ".jpg", ".jpeg", ".xlsx"}
    files = sorted(
        [
            p
            for p in root.rglob("*")
            if p.is_file()
            and p.suffix.lower() in supported
            and "学习进度" not in p.parts
            and not p.name.startswith("~$")
        ]
    )

    print(f"# 资料扫描摘要：{root}（共 {len(files)} 个文件）")
    print("提示：首次开课只读考纲/往年题/目录，单章正文请在上该章时用 `extract` 按页/按节读取以节省额度。\n")

    for f in files:
        rel = f.relative_to(root)
        size_kb = f.stat().st_size / 1024.0
        ext = f.suffix.lower()
        print(f"## {rel} ({size_kb:.1f} KB)")
        try:
            if ext == ".docx":
                headings, full = _extract_docx(f)
                print(f"  类型: Word (.docx) | 总字数≈{len(full)}")
                preview = headings[:12] if headings else [ln[:70] for ln in full.splitlines()[:6] if ln.strip()]
                for h in preview:
                    print(f"  - {h}")
            elif ext == ".pptx":
                total, titles, _ = _extract_pptx(f)
                print(f"  类型: PPT (.pptx) | 共 {total} 页")
                for t in titles[:10]:
                    print(f"  - {t}")
                if len(titles) > 10:
                    print(f"  - ... 其余 {len(titles) - 10} 页（用 extract --slides N-M 按需读）")
            elif ext == ".pdf":
                total, status, txt = _extract_pdf(f, preview_pages=args.preview_pages)
                pages_str = f"共 {total} 页" if total >= 0 else "页数未知"
                print(f"  类型: PDF | {pages_str} | 状态: {status}")
                if status == "SCANNED_OR_IMAGE_PDF":
                    print("  - ⚠ 扫描版/纯图 PDF：文字提取为空，请勿盲猜内容；需要时按具体页码做视觉读取或请用户发考纲截图。")
                elif txt:
                    lines = [ln.strip() for ln in txt.splitlines() if ln.strip() and not ln.startswith("--- [Page")]
                    for ln in lines[:10]:
                        print(f"  - {ln[:75]}")
            elif ext in {".md", ".txt"}:
                content = f.read_text(encoding="utf-8", errors="replace")
                headings = [ln.strip() for ln in content.splitlines() if ln.strip().startswith("#")][:10]
                print(f"  类型: 文本 ({ext}) | 总字数={len(content)}")
                preview = headings or [ln.strip()[:75] for ln in content.splitlines() if ln.strip()][:6]
                for ln in preview:
                    print(f"  - {ln}")
            elif ext in {".doc", ".ppt"}:
                print(f"  - ⚠ 旧版二进制格式 ({ext})：建议另存为 {ext}x 或 PDF 后再精确提取。")
            else:
                print(f"  - 图片/表格文件 ({ext})：可在对应章节按需用视觉工具查看。")
        except Exception as exc:
            print(f"  - ⚠ 读取摘要失败: {exc}")
        print()
    return 0


def cmd_extract(args: argparse.Namespace) -> int:
    path = Path(args.file).expanduser().resolve()
    if not path.exists():
        print(f"错误：文件不存在 -> {path}", file=sys.stderr)
        return 1

    ext = path.suffix.lower()
    text = ""
    meta = ""
    if ext == ".docx":
        _, text = _extract_docx(path)
        meta = f"DOCX 全文提取 ({len(text)} chars)"
    elif ext == ".pptx":
        srange = _parse_range(args.slides)
        total, _, text = _extract_pptx(path, slide_range=srange)
        meta = f"PPTX slides={args.slides or 'all'} (total={total})"
    elif ext == ".pdf":
        prange = _parse_range(args.pages or "1-8")
        total, status, text = _extract_pdf(path, page_range=prange)
        meta = f"PDF pages={args.pages or '1-8'} (total={total}, status={status})"
        if status == "SCANNED_OR_IMAGE_PDF":
            print(f"[{meta}]\n⚠ 该页范围为扫描图，无内嵌文字。请使用支持视觉的文件读取工具只读指定页，切勿编造内容。")
            return 0
    elif ext in {".md", ".txt"}:
        text = path.read_text(encoding="utf-8", errors="replace")
        meta = f"TEXT ({len(text)} chars)"
    else:
        print(f"暂不支持直接提取文本的格式: {ext}", file=sys.stderr)
        return 1

    if args.grep:
        pattern = re.compile(args.grep, re.I)
        lines = text.splitlines()
        matched_chunks: List[str] = []
        ctx = 3
        used = set()
        for i, ln in enumerate(lines):
            if pattern.search(ln):
                for j in range(max(0, i - ctx), min(len(lines), i + ctx + 1)):
                    if j not in used:
                        used.add(j)
                        matched_chunks.append(f"L{j + 1}: {lines[j]}")
        text = "\n".join(matched_chunks) if matched_chunks else f"（未匹配到关键词：{args.grep}）"

    truncated = False
    if len(text) > args.max_chars:
        text = text[: args.max_chars]
        truncated = True

    print(f"# Extract: {path.name} | {meta}")
    print(text)
    if truncated:
        print(f"\n... [已按 --max-chars {args.max_chars} 截断以保护额度；请用 --pages / --slides / --grep 缩小范围]")
    return 0


# ---------------------------------------------------------------------------
# Progress & Countdown Status Engine
# ---------------------------------------------------------------------------

def _parse_date(s: str) -> Optional[dt.date]:
    m = re.search(r"(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if not m:
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _parse_md_table(text: str) -> List[List[str]]:
    rows: List[List[str]] = []
    for raw in text.splitlines():
        ln = raw.strip()
        if not (ln.startswith("|") and ln.endswith("|")):
            continue
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if all(re.match(r"^[-:\s]*$", c) for c in cells):
            continue
        rows.append(cells)
    return rows


def cmd_status(args: argparse.Namespace) -> int:
    pdir = Path(args.dir).expanduser().resolve()
    today = _parse_date(args.today) if args.today else dt.date.today()
    if today is None:
        print(f"错误：无效日期 {args.today}", file=sys.stderr)
        return 1

    if not pdir.exists():
        print(f"STATUS: UNINITIALIZED | 目录不存在：{pdir}")
        print("下一步：执行「首次开课」流程，创建 学习进度/ 下的配置文件。")
        return 0

    cfg_path = pdir / "科目配置.md"
    points_path = pdir / "考点清单.md"
    mastery_path = pdir / "掌握度.md"
    errors_path = pdir / "错题本.md"
    plan_path = pdir / "每日计划.md"

    print(f"# 学习进度仪表盘（今天：{today.isoformat()}）")

    # 1. Parse exam dates from 科目配置.md
    exams: List[Tuple[dt.date, str, int]] = []
    daily_blocks = 2
    if cfg_path.exists():
        cfg_txt = cfg_path.read_text(encoding="utf-8", errors="replace")
        for ln in cfg_txt.splitlines():
            if "考期" in ln:
                d = _parse_date(ln)
                if d:
                    subj_m = re.search(r"[→>：:]\s*([^\s（(]+)", ln.split(str(d.year), 1)[-1])
                    subj = subj_m.group(1).strip() if subj_m else "未命名科目"
                    exams.append((d, subj, (d - today).days))
            if "每天" in ln or "可用时间" in ln:
                bm = re.search(r"(\d+)\s*[×x个]\s*25", ln) or re.search(r"(\d+)\s*block", ln, re.I)
                if bm:
                    daily_blocks = max(1, int(bm.group(1)))
    exams.sort(key=lambda x: x[0])

    if exams:
        print("\n## 考期倒计时")
        for d, subj, days_left in exams:
            tag = "（今天考试！）" if days_left == 0 else (f"还有 {days_left} 天" if days_left > 0 else f"已结束 {-days_left} 天")
            cram = " [冲刺模式 ≤7天]" if 0 < days_left <= 7 else ""
            print(f"- {subj}：{d.isoformat()} → **{tag}**{cram}")
    else:
        print("\n- ⚠ 尚未在 `科目配置.md` 中解析到考期。")

    # 2. Parse 考点清单.md
    points: Dict[str, Dict[str, str]] = {}
    if points_path.exists():
        ptxt = points_path.read_text(encoding="utf-8", errors="replace")
        for row in _parse_md_table(ptxt):
            if len(row) >= 5 and re.match(r"^[A-Za-z]{2,4}-\d{2}-\d{2}$", row[0]):
                points[row[0]] = {"name": row[1], "req": row[2], "qtype": row[3], "weight": row[4]}

    # 3. Parse 掌握度.md
    mastery: Dict[str, Dict[str, str]] = {}
    due_mastery: List[str] = []
    post_exam_warnings: List[str] = []
    subj_exam_map: Dict[str, dt.date] = {}
    for d, subj, _ in exams:
        if "药剂" in subj:
            subj_exam_map["YJ"] = d
        elif "波谱" in subj:
            subj_exam_map["BP"] = d

    if mastery_path.exists():
        mtxt = mastery_path.read_text(encoding="utf-8", errors="replace")
        for row in _parse_md_table(mtxt):
            if len(row) >= 6 and re.match(r"^[A-Za-z]{2,4}-\d{2}-\d{2}$", row[0]):
                pid, pname, state, streak, last_d, next_d = row[:6]
                mastery[pid] = {
                    "name": pname,
                    "state": state,
                    "streak": streak,
                    "last": last_d,
                    "next": next_d,
                }
                nd = _parse_date(next_d)
                if state == "学习中" and nd and nd <= today:
                    due_mastery.append(f"{pid} {pname}（计划复现 {nd.isoformat()}，连对 {streak}）")
                prefix = pid.split("-")[0]
                if state != "已掌握" and nd and prefix in subj_exam_map and nd >= subj_exam_map[prefix]:
                    post_exam_warnings.append(
                        f"{pid} 下次复现日 {nd.isoformat()} ≥ 考期 {subj_exam_map[prefix].isoformat()}，需提前到考前！"
                    )

    # 4. Parse 错题本.md
    due_errors: List[str] = []
    active_errors = 0
    if errors_path.exists():
        etxt = errors_path.read_text(encoding="utf-8", errors="replace")
        blocks = re.split(r"^###\s+", etxt, flags=re.M)
        for blk in blocks[1:]:
            lines = blk.strip().splitlines()
            if not lines:
                continue
            header = lines[0].strip()
            body = "\n".join(lines[1:])
            if "✓" in header or re.search(r"状态[：:]\s*已清", body):
                continue
            active_errors += 1
            pid_m = re.search(r"考点[：:]\s*([A-Za-z]{2,4}-\d{2}-\d{2})", body)
            pid = pid_m.group(1) if pid_m else "未知考点"
            dates = [_parse_date(m.group(0)) for m in re.finditer(r"20\d{2}[-/.]\d{1,2}[-/.]\d{1,2}", body)]
            valid_dates = [d for d in dates if d is not None]
            # Check status (0/2 -> first review date; 1/2 -> second review date)
            st_m = re.search(r"[（(](\d+)/2[)）]", body)
            stage = int(st_m.group(1)) if st_m else 0
            target_d = valid_dates[min(stage, len(valid_dates) - 1)] if valid_dates else today
            if target_d <= today:
                due_errors.append(f"{header}（考点 {pid}，应复现 {target_d.isoformat()}，进度 {stage}/2）")

    # 5. Coverage & Cram Capacity Analysis
    if points:
        by_weight: Dict[str, List[str]] = {"★★★": [], "★★": [], "★": []}
        counts = {"已掌握": 0, "学习中": 0, "未学": 0}
        unmastered_3star_by_prefix: Dict[str, int] = {}
        for pid, info in points.items():
            st = mastery.get(pid, {}).get("state", "未学")
            if st not in counts:
                st = "未学"
            counts[st] += 1
            w = "★★★" if "★★★" in info["weight"] else ("★★" if "★★" in info["weight"] else "★")
            if st != "已掌握":
                by_weight[w].append(pid)
                if w == "★★★":
                    pref = pid.split("-")[0]
                    unmastered_3star_by_prefix[pref] = unmastered_3star_by_prefix.get(pref, 0) + 1

        print(
            f"\n## 考点覆盖（总 {len(points)} 个：已掌握 {counts['已掌握']} / 学习中 {counts['学习中']} / 未学 {counts['未学']}）"
        )
        print(
            f"- 未掌握分布：★★★ 核心 {len(by_weight['★★★'])} 个 ｜ ★★ 常考 {len(by_weight['★★'])} 个 ｜ ★ 了解 {len(by_weight['★'])} 个"
        )
        for d, subj, days_left in exams:
            if days_left <= 0:
                continue
            pref = "YJ" if "药剂" in subj else ("BP" if "波谱" in subj else "")
            rem_3star = unmastered_3star_by_prefix.get(pref, 0)
            needed_blocks = (rem_3star + 2) // 3
            study_days = max(1, days_left - 1)  # Leave at least 1 day before exam for mock + error clearing
            avail_blocks = study_days * daily_blocks
            if needed_blocks > avail_blocks:
                print(
                    f"- ⚠ **冲刺容量预警（{subj}）**：考前可排新课约 {avail_blocks} 个 block（{study_days}天×{daily_blocks}），"
                    f"但未掌握 ★★★ 考点仍有 {rem_3star} 个（需 {needed_blocks} 个 block）！建议每天增至 "
                    f"{(needed_blocks + study_days - 1) // study_days} 个 block，且暂停 ★ 考点微课（改考前速览）。"
                )

    # 6. Today's blocks in 每日计划.md
    todo_blocks: List[str] = []
    if plan_path.exists():
        pl_txt = plan_path.read_text(encoding="utf-8", errors="replace")
        in_today = False
        for ln in pl_txt.splitlines():
            s = ln.strip()
            if s.startswith("## "):
                in_today = "今天" in s or today.strftime("%m-%d") in s
                continue
            if in_today and s.startswith("- [ ]"):
                todo_blocks.append(s[5:].strip())

    print(f"\n## 待办与到期复现（在册未清错题：{active_errors} 道）")
    print(f"- 到期错题（{len(due_errors)}）：" + ("；".join(due_errors[:5]) if due_errors else "无"))
    print(f"- 到期掌握度二次确认（{len(due_mastery)}）：" + ("；".join(due_mastery[:5]) if due_mastery else "无"))
    print(f"- 今日未完计划（{len(todo_blocks)}）：" + ("；".join(todo_blocks[:3]) if todo_blocks else "无（按权重取下一组）"))
    for w in post_exam_warnings[:5]:
        print(f"- ⚠ 排期越界：{w}")

    # 7. Next Action Recommendation
    total_due = len(due_errors) + len(due_mastery)
    print("\n## 本轮推荐动作")
    if total_due >= 3:
        print("→ **进入「错题/到期复现清剿轮」**（到期项 ≥ 3，无需生成新 HTML 微课，直接在终端出 3–5 道变式复现题清库存）。")
    elif todo_blocks:
        extra = f"，并在通关测验中穿插 {total_due} 道到期复现题" if total_due > 0 else ""
        print(f"→ **执行今日计划首项**：`{todo_blocks[0]}`{extra}。")
    else:
        print("→ **按最近考期的未掌握 ★★★ 考点组推进下一节微课**。")
    return 0


# ---------------------------------------------------------------------------
# HTML Micro-Lesson 10-Point QA Validator
# ---------------------------------------------------------------------------

class _LessonAuditor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.external_urls: List[str] = []
        self.h2_texts: List[str] = []
        self.card_paragraphs: List[str] = []
        self.quiz_count = 0
        self.current_quiz_opts: List[Tuple[str, str]] = []
        self.quizzes: List[List[Tuple[str, str]]] = []
        self.has_steps = False
        self.has_slider = False
        self.has_reveal = False
        self.has_compare = False
        self.has_visual_container = False
        self.inline_svg_count = 0
        self._in_h2 = False
        self._h2_buf: List[str] = []
        self._card_depth = 0
        self._div_stack: List[bool] = []
        self._in_p = False
        self._p_buf: List[str] = []
        self._in_quiz = False
        self._quiz_depth = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        adict = {k: (v or "") for k, v in attrs}
        cls = set(adict.get("class", "").split())

        for attr_name in ("src", "href"):
            val = adict.get(attr_name, "").strip()
            if re.match(r"^(https?:)?//", val, re.I):
                self.external_urls.append(f"<{tag} {attr_name}=\"{val}\">")

        if tag == "div":
            is_card = "card" in cls
            self._div_stack.append(is_card)
            if is_card:
                self._card_depth += 1
            if "quiz" in cls:
                self.quiz_count += 1
                self._in_quiz = True
                self._quiz_depth = 1
                self.current_quiz_opts = []
            elif self._in_quiz:
                self._quiz_depth += 1

        if "compare" in cls:
            self.has_compare = True
        if "struct" in cls or "spectrum" in cls or "flow" in cls:
            self.has_visual_container = True
        if "data-steps" in adict:
            self.has_steps = True
        if "data-slider" in adict:
            self.has_slider = True
        if "data-reveal" in adict:
            self.has_reveal = True

        if tag == "svg" and adict.get("aria-hidden") != "true" and "icon" not in cls:
            self.inline_svg_count += 1

        if tag == "h2":
            self._in_h2 = True
            self._h2_buf = []
        if tag == "p" and self._card_depth > 0 and not self._in_quiz:
            self._in_p = True
            self._p_buf = []

        if self._in_quiz and "opt" in cls:
            self.current_quiz_opts.append((adict.get("data-correct", ""), adict.get("data-why", "").strip()))

    def handle_endtag(self, tag: str) -> None:
        if tag == "div":
            if self._div_stack:
                was_card = self._div_stack.pop()
                if was_card:
                    self._card_depth -= 1
            if self._in_quiz:
                self._quiz_depth -= 1
                if self._quiz_depth <= 0:
                    self._in_quiz = False
                    self.quizzes.append(self.current_quiz_opts)
        elif tag == "h2" and self._in_h2:
            self._in_h2 = False
            self.h2_texts.append("".join(self._h2_buf).strip())
        elif tag == "p" and self._in_p:
            self._in_p = False
            txt = re.sub(r"\s+", " ", "".join(self._p_buf)).strip()
            if txt:
                self.card_paragraphs.append(txt)

    def handle_data(self, data: str) -> None:
        if self._in_h2:
            self._h2_buf.append(data)
        if self._in_p:
            self._p_buf.append(data)


def _open_in_browser(path: Path) -> bool:
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        elif sys.platform.startswith("win"):
            os.startfile(str(path))  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(path)])
        return True
    except Exception as exc:
        print(f"提示：自动打开浏览器未成功（{exc}），请手动打开：{path}")
        return False


def cmd_validate(args: argparse.Namespace) -> int:
    path = Path(args.html).expanduser().resolve()
    if not path.exists():
        print(f"错误：HTML 文件不存在 -> {path}", file=sys.stderr)
        return 1

    raw = path.read_text(encoding="utf-8", errors="replace")
    auditor = _LessonAuditor()
    auditor.feed(raw)

    errors: List[str] = []
    warnings: List[str] = []

    # 1. Zero external CDN / links
    if auditor.external_urls:
        errors.append(f"存在外链/CDN（必须 100% 离线自包含）：{', '.join(auditor.external_urls[:3])}")

    # 2. Five-block order check
    required_blocks = [
        ("① 直觉", r"(直觉|感觉|类比)"),
        ("② 原理", r"(原理|机制|结构|谱)"),
        ("③ 对照", r"(对照|对比|区分|差异)"),
        ("④ 考点", r"(考点|采分|怎么考)"),
        ("⑤ 自测", r"(自测|小测|练习)"),
    ]
    h2_joined = " -> ".join(auditor.h2_texts)
    last_idx = -1
    for label, pat in required_blocks:
        found = next((i for i, h in enumerate(auditor.h2_texts) if re.search(pat, h)), None)
        if found is None:
            errors.append(f"缺少固定区块 {label}（当前 h2：{h2_joined or '无'}）")
        elif found < last_idx:
            errors.append(f"区块顺序错误：{label} 出现在前序区块之前（当前 h2：{h2_joined}）")
        else:
            last_idx = found

    # 3. Header metadata check (exam point ID + countdown)
    if not re.search(r"([A-Z]{2,4}-\d{2}-\d{2}|替换成|示例)", raw):
        warnings.append("顶部未检测到标准考点编号（如 YJ-13-01 / BP-03-01）。")
    if not re.search(r"(距.*考.*\d+\s*天|今天考试|示例页)", raw):
        errors.append("顶部标题卡缺少「距考试 N 天」倒计时标签。")

    # 4. Visual diagram check
    has_js_plot = bool(re.search(r"Kaikai(Plot|Chem)\.", raw))
    if not (auditor.inline_svg_count > 0 or auditor.has_visual_container or has_js_plot):
        errors.append("缺少机制图 / 结构式 SVG / 谱图 SVG / 流程可视化容器（违反视觉优先原则）。")
    if not auditor.has_compare:
        errors.append("缺少 `.compare` 并排对照组件。")

    # 5. Interactive widgets & quiz option feedback
    if not (auditor.has_steps or auditor.has_slider or auditor.has_reveal):
        warnings.append("未检测到分步演示 `[data-steps]` 或滑块 `[data-slider]`，建议至少配 1 个动态交互。")
    if auditor.quiz_count == 0:
        errors.append("缺少 `.quiz` 自测交互题。")
    for idx, opts in enumerate(auditor.quizzes, start=1):
        if len(opts) < 2:
            errors.append(f"自测第 {idx} 题选项数不足（需 4 选 1）。")
            continue
        correct_n = sum(1 for c, _ in opts if c == "1")
        if correct_n != 1:
            errors.append(f"自测第 {idx} 题 `data-correct=\"1\"` 数量为 {correct_n}（必须恰好 1 个正确项）。")
        missing_why = [i + 1 for i, (_, why) in enumerate(opts) if not why]
        if missing_why:
            errors.append(f"自测第 {idx} 题第 {missing_why} 个选项缺少 `data-why` 错因/解析说明。")

    # 6. ADHD card prose length & emoji clutter
    long_ps = [p for p in auditor.card_paragraphs if len(p) > 95 and "教学示意" not in p]
    if long_ps:
        warnings.append(f"有 {len(long_ps)} 段卡片正文超过 95 字（ADHD 规范要求 ≤60 字/卡，超长请拆为图表）：「{long_ps[0][:40]}…」")

    emojis = re.findall(r"[\U0001F300-\U0001FAFF]", raw)
    if len(emojis) > 3:
        warnings.append(f"检测到 {len(emojis)} 个装饰性 Emoji（规范要求统一使用内联 Lucide SVG 图标）。")

    if errors:
        print(f"FAIL: {path.name} 未通过微课质量校验（{len(errors)} 项错误，{len(warnings)} 项警告）")
        for e in errors:
            print(f"  [✗] {e}")
        for w in warnings:
            print(f"  [!] {w}")
        return 1

    print(f"PASS: {path.name} 通过全部硬性校验（h2={len(auditor.h2_texts)}, quiz={auditor.quiz_count}, warnings={len(warnings)}）")
    for w in warnings:
        print(f"  [!] {w}")

    if args.open:
        _open_in_browser(path)
    return 0


def main() -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="kaikaiStudy deterministic helper CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_status = sub.add_parser("status", help="查看考期倒计时、到期错题/复现、冲刺容量预警与本轮推荐目标")
    p_status.add_argument("--dir", default="./学习进度", help="学习进度目录路径（默认 ./学习进度）")
    p_status.add_argument("--today", default=None, help="指定日期 YYYY-MM-DD（默认系统当天）")
    p_status.set_defaults(func=cmd_status)

    p_scan = sub.add_parser("scan", help="轻量扫描资料目录（不吞整本教材，保护额度）")
    p_scan.add_argument("dir", help="资料文件夹路径")
    p_scan.add_argument("--preview-pages", type=int, default=5, help="PDF 预览前 N 页（默认 5）")
    p_scan.set_defaults(func=cmd_scan)

    p_ext = sub.add_parser("extract", help="按页/按幻灯片/按关键词精读单章资料（带字数上限保护）")
    p_ext.add_argument("file", help="资料文件路径 (.pdf / .docx / .pptx / .md / .txt)")
    p_ext.add_argument("--pages", default=None, help="PDF 页码范围，如 12-20（默认 1-8）")
    p_ext.add_argument("--slides", default=None, help="PPTX 幻灯片范围，如 1-15")
    p_ext.add_argument("--grep", default=None, help="按正则/关键词过滤段落（含上下文 3 行）")
    p_ext.add_argument("--max-chars", type=int, default=12000, help="最大输出字符数（默认 12000）")
    p_ext.set_defaults(func=cmd_extract)

    p_val = sub.add_parser("validate", help="校验微课 HTML 是否符合五块结构、零外链、交互解析等硬规范")
    p_val.add_argument("html", help="微课 HTML 文件路径")
    p_val.add_argument("--open", action="store_true", help="校验通过后自动跨平台打开浏览器")
    p_val.set_defaults(func=cmd_validate)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
