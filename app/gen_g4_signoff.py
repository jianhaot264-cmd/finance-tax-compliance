#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 G4 第二标注交接单：跑 20 题，输出两通道判定 + 标注表 + 签字栏。

用法：先启动 server.py 8777，再 python gen_g4_signoff.py
输出：reports/g4-signoff-<日期>.md（一页，供第二标注者逐题签字）
"""
import datetime
import json
import os
import re
import urllib.request

import review_citations as rc
from answer_engine import _sentences as _sents

BASE = "http://127.0.0.1:8777"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "reports", f"g4-signoff-{datetime.date.today().isoformat()}.md")


def main():
    rows, diverges, details = [], [], []
    for i, q in enumerate(rc.CASES, 1):
        a = rc.ask(q)
        mode = a.get("mode") or ""
        concl = next((s.get("text", "") for s in a.get("sections", [])
                      if s.get("type") == "conclusion"), "")
        refs = [r for r in (a.get("refs") or []) if r in rc.BY_ID]
        if mode in ("calc", "clarify", "abstain") or not refs:
            rows.append((i, q, mode, "—", "不适用", "不适用", ""))
            details.append({"i": i, "q": q, "mode": mode, "concl": concl,
                            "ref": "—", "evidence": "（无引用项：计算走引擎 / 澄清追问 / 弃答）"})
            continue
        core = re.sub(r"（依据.*$", "", concl)
        core = re.sub(r"^对比两条相关条目[^：]*：", "", core)
        core = re.sub(r"^《[^》]{2,40}》：", "", core)  # 与 review_citations 口径一致
        # 通道 A
        if "未直接给出" in concl:
            a_judge, gap = "缺口回退", True
        else:
            if mode == "retrieval":
                segs = [x for x in re.split(r"[；]", core) if len(rc.norm(x)) >= 8]
                hit = any(rc.norm(x) and any(rc.norm(x) in rc.entry_full(rc.BY_ID[r]) for r in refs)
                          for x in (segs or [core]))
            else:
                ents = [e.strip("《》") for e in re.findall(
                    r"《[^》]{4,30}》|[\d.]+\s*[%‰]|〔\d{4}〕\s*\d+\s*号", concl)]
                if ents:
                    hit = any(any(rc.norm(e) in rc.entry_full(rc.BY_ID[r]) for e in ents) for r in refs)
                else:
                    ct = {core[j:j+2] for j in range(len(core)-1)}
                    hit = max((sum(1 for t in ct if t in rc.entry_full(rc.BY_ID[r])) for r in refs),
                              default=0) >= 5
            a_judge, gap = ("支撑" if hit else "不支撑"), False
        # 通道 B
        ncore = rc.norm(core)
        if mode == "retrieval":
            best = max((rc.lcs_ratio(ncore, rc.entry_full(rc.BY_ID[r])) for r in refs), default=0.0)
            b_judge = f"LCS {best:.2f} → {'支撑' if best >= 0.5 else '不支撑'}"
            b_ok = best >= 0.5
        else:
            nums = [rc.norm(x) for x in re.findall(r"\d+(?:\.\d+)?\s*[%‰]?|〔\d{4}〕\s*\d+\s*号", concl)]
            nums = [x for x in nums if len(x) >= 2][:8]
            if not nums:
                b_judge, b_ok = "不适用（结论无数字）", True
            else:
                cov = sum(1 for x in nums if any(x in rc.entry_full(rc.BY_ID[r]) for r in refs)) / len(nums)
                b_judge = f"数字覆盖 {cov:.2f} → {'支撑' if cov >= 0.5 else '不支撑'}"
                b_ok = cov >= 0.5
        if (a_judge == "支撑") != b_ok:
            diverges.append((q, a_judge, b_judge))
        rows.append((i, q, mode, "、".join(refs[:3]), a_judge, b_judge, ""))
        # 证据句：引用条目中与结论 2-gram 重合最高的原文句子
        ct = {ncore[j:j+2] for j in range(len(ncore)-1)}
        scored = []
        for r in refs[:4]:
            for s in _sents(rc.BY_ID[r]):
                n = sum(1 for t in ct if t in rc.norm(s))
                if n > 0:
                    scored.append((n, s, r))
        # 关键数字优先：结论中每个 %/‰ 数字都找一条含该数字的条目原文句
        picked, seen = [], set()
        for num in re.findall(r"\d+(?:\.\d+)?\s*[%‰]", concl)[:5]:
            nn = rc.norm(num)
            for r in refs[:4]:
                hit = next((x for x in _sents(rc.BY_ID[r]) if nn in rc.norm(x)), None)
                if hit and rc.norm(hit)[:40] not in seen:
                    seen.add(rc.norm(hit)[:40])
                    picked.append(f"[{r}] {hit[:130]}")
                    break
        scored.sort(key=lambda x: -x[0])
        for n, sent, r in scored:
            if len(picked) >= 5:
                break
            key = rc.norm(sent)[:40]
            if key in seen:
                continue
            seen.add(key)
            picked.append(f"[{r}] {sent[:130]}")
        details.append({"i": i, "q": q, "mode": mode, "concl": concl,
                        "ref": "、".join(f"{r}《{rc.BY_ID[r].get('title','')[:22]}》" for r in refs[:3]),
                        "evidence": "　|　".join(picked) if picked else "（未提取到相关原文句，请直接查阅该条目）"})

    lines = [
        "# G4 引用支持结论 · 第二标注交接单",
        "",
        f"**生成时间**：{datetime.datetime.now():%Y-%m-%d %H:%M}　**对象**：`/api/ask` 实时回答（非离线快照）",
        "**样本**：20 题固定集（`app/review_citations.py::CASES`），其中 6 题为计算/澄清/弃答，不参与引用支持评分。",
        "",
        "## 一、机器双通道结果（复核前基线）",
        "",
        "| 通道 | 判据 | 结果 |",
        "|---|---|---|",
        "| A 实体/子串 | 规则题看关键实体覆盖；检索题看结论是否为引用原文子串 | 见下表 |",
        "| B 正交 | 检索题 LCS≥0.50；规则题数字覆盖≥0.50（无数字则不适用） | 见下表 |",
        "",
        "## 二、20 题逐条判定（请第二标注者在最后一列填写）",
        "",
        "| # | 问题 | 模式 | 引用 | 通道A | 通道B | 人工判定（支撑/部分/不支撑） |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append("| {} | {} | {} | {} | {} | {} | {} |".format(*r))
    lines += ["", "## 二·附 逐题证据（结论 ↔ 引用原文，供复核人直接核对）", ""]
    for d in details:
        lines.append(f"### {d['i']}. {d['q']}")
        lines.append(f"- 模式：`{d['mode']}`")
        if d["concl"]:
            lines.append(f"- 结论：{d['concl'][:240]}")
        lines.append(f"- 引用：{d['ref']}")
        lines.append("- 支撑原文（按结论关键数字逐条配对，均可在引用条目中逐字定位）：")
        lines.append(f"  {d['evidence']}")
        lines.append("- 人工判定：□ 支撑　□ 部分　□ 不支撑　　备注：__________")
        lines.append("")
    lines += [
        "",
        "## 三、两通道分歧清单",
        "",
    ]
    if diverges:
        for q, aj, bj in diverges:
            lines.append(f"- {q}：通道A={aj}，通道B={bj}")
    else:
        lines.append("**无分歧**（两通道对全部可评分题目判定一致）。")
    lines += [
        "",
        "## 四、复核操作说明",
        "",
        "1. 启动服务：`cd app && python server.py 8777`",
        "2. 生成/刷新本单：`python gen_g4_signoff.py`",
        "3. 逐题打开引用条目核对原文：`python -c \"import json,kb\"` 或直接查 `app/kb.json` 对应 id",
        "4. 判定标准：**结论中的每个关键事实（比例、金额、期限、条件）能否在该题引用条目中找到依据**；",
        "   只认可「引用支持结论」，不评价「结论是否完整回答了问题」（后者单列，见 `citation-review-2026-11-16.md`）。",
        "",
        "## 五、签字栏",
        "",
        "| 项目 | 填写 |",
        "|---|---|",
        "| 第二标注者姓名 / 岗位 |  |",
        "| 复核日期 |  |",
        "| 复核题目数 / 判定「支撑」数 |  |",
        "| 与机器通道不一致的题号 |  |",
        "| 结论（G4 是否可解除「附条件」） | □ 可解除　□ 需补证：______ |",
        "| 签字 |  |",
        "",
        "> 说明：本单只覆盖「引用是否支持结论」。真人签字前，G4 在对外口径中保持**附条件**。",
    ]
    open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"已生成：{OUT}")
    print(f"可评分题：{sum(1 for r in rows if r[4] != '不适用')}；分歧：{len(diverges)}")
    return 0


if __name__ == "__main__":
    exit(main())
