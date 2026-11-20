#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""机审通道：校验每条结论是否为引用条目的原文子串（防生成式编造）。
与人工标注表交叉形成"人工+机审"双通道（不是双人复核）。
运行前先启动 server.py 8777。"""
import json
import re
import unicodedata
import urllib.request

BASE = "http://127.0.0.1:8777"
CASES = [
 "业务招待费扣除比例是多少？", "员工自愿放弃社保有效吗？", "法条写2.5%但你们说8%，到底听谁的？",
 "稳岗返还2026年还能申请吗？", "税务行政复议的申请期限是多久？", "税法与会计处理有什么区别？",
 "税收协定怎么查？", "有的政策说2027年到期，还能享受吗？", "发票丢失了怎么办？",
 "增值税法什么时候施行？", "小规模纳税人开票还能免增值税吗？", "赊销收入什么时候确认？",
 "固定资产折旧怎么算？", "增值税进项留抵和即征即退有什么区别？", "中小企业怎么划型？我算小微吗？",
 "外籍个人补贴免税政策还能用吗？", "发票抬头开错能重开吗？", "小规模纳税人能开专票吗？",
 "企业所得税季度预缴怎么算？", "个人所得税汇算清缴什么时候办？",
]
kb = json.load(open("kb.json", encoding="utf-8"))
BY_ID = {e["id"]: e for e in kb["entries"]}

def norm(s):
    s = re.sub(r"[①②③④⑤⑥⑦⑧⑨⑩⑪⑫]", "", str(s or ""))
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"[\s\*`#|，,。；;：:、（）()「」“”\"'\-—＝=~～＞<>①②③④⑤⑥⑦⑧⑨⑩]", "", s)

def entry_full(e):
    f = e.get("fields") or {}
    return norm(str(e.get("title", "")) + "".join(str(f.get(k, "")) for k in
                        ("核心条款", "合规要点", "定义", "公布/施行", "时效性")) + str(e.get("body_md", "")))

def ask(q):
    req = urllib.request.Request(BASE + "/api/ask",
        data=json.dumps({"q": q}).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())["answer"]

def lcs_ratio(a, b):
    """最长公共子序列覆盖率：len(LCS)/len(a)。用于通道 B 的正交校验。"""
    if not a:
        return 0.0
    a, b = a[:300], b[:3000]
    prev = [0] * (len(b) + 1)
    for ca in a:
        cur = [0]
        for j, cb in enumerate(b, 1):
            cur.append(prev[j - 1] + 1 if ca == cb else max(prev[j], cur[-1]))
        prev = cur
    return prev[-1] / len(a)


def main():
    ok = gap = checked = 0
    for q in CASES:
        a = ask(q)
        mode = a.get("mode")
        concl = next((s.get("text", "") for s in a.get("sections", [])
                      if s.get("type") == "conclusion"), "")
        refs = [r for r in (a.get("refs") or []) if r in BY_ID]
        if mode in ("calc", "clarify", "abstain") or not refs:
            continue
        checked += 1
        if "未直接给出" in concl:
            gap += 1
            continue
        core = re.sub(r"（依据.*$", "", concl)  # 依据后缀可能含嵌套括号，直接截断
        core = re.sub(r"^对比两条相关条目[^：]*：", "", core)
        if mode == "retrieval":
            # 检索模式：结论必须是引用条目的原文子串（先剥掉《标题》：前缀）
            core2 = re.sub(r"^《[^》]{2,40}》：", "", core)
            segs = [s for s in re.split(r"[；]", core2) if len(norm(s)) >= 8]
            hit = any(norm(seg) and any(norm(seg) in entry_full(BY_ID[r]) for r in refs)
                      for seg in (segs or [core2]))
        else:
            # 规则模式：精编结论，校验关键实体（书名号法规名/百分比/文号）被引用条目覆盖
            ents = re.findall(r"《[^》]{4,30}》|[\d.]+\s*[%‰]|〔\d{4}〕\s*\d+\s*号", concl)
            ents = [e.strip("《》") for e in ents]
            if ents:
                hit = any(any(norm(e) in entry_full(BY_ID[r]) for e in ents) for r in refs)
            else:
                # 无书名号/数字实体时，用结论 2-gram 覆盖率判定
                ct = {core[i:i+2] for i in range(len(core)-1)}
                best_hits = max((sum(1 for t in ct if t in entry_full(BY_ID[r])) for r in refs),
                                default=0)
                hit = best_hits >= 5
        if hit:
            ok += 1
        else:
            print(f"FAIL 引用不支撑: {q[:22]} | mode={mode} | {concl[:90]}")
    print(f"通道A（实体覆盖/原文子串）：{ok}/{checked} 条结论获引用支撑"
          f"（另有 {gap} 条诚实缺口回退不计入）")

    # 通道 B（正交算法）：结论核心与引用条目的最长公共子序列覆盖率 ≥0.5
    ok_b, diverge = 0, []
    for q in CASES:
        a = ask(q)
        mode = a.get("mode")
        concl = next((s.get("text", "") for s in a.get("sections", [])
                      if s.get("type") == "conclusion"), "")
        refs = [r for r in (a.get("refs") or []) if r in BY_ID]
        if mode in ("calc", "clarify", "abstain") or not refs or "未直接给出" in concl:
            continue
        core = norm(re.sub(r"（依据.*$", "", re.sub(r"^对比两条相关条目[^：]*：", "", concl)))
        if mode == "retrieval":
            # 检索模式：结论必须是原文摘录 → LCS 覆盖率
            best = max((lcs_ratio(core, entry_full(BY_ID[r])) for r in refs), default=0.0)
            hit_b = best >= 0.5
        else:
            # 规则精编答案是综合改写 → 用数字/百分比的覆盖（与通道A的书名号实体正交）
            nums = re.findall(r"\d+(?:\.\d+)?\s*[%‰]?|〔\d{4}〕\s*\d+\s*号", concl)
            nums = [norm(x) for x in nums if len(norm(x)) >= 2][:8]
            if not nums:
                continue  # 结论无数字 → 通道 B 不适用，跳过（不计入分母）
            cov = sum(1 for x in nums if any(x in entry_full(BY_ID[r]) for r in refs)) / len(nums)
            best = cov
            hit_b = cov >= 0.5
        if hit_b:
            ok_b += 1
        else:
            diverge.append((q, round(best, 2)))
    print(f"通道B（检索=LCS≥0.5 / 规则=数字覆盖≥0.5）：{ok_b}/{ok_b + len(diverge)} 条适用结论获引用支撑（{checked - ok_b - len(diverge)} 条不适用已跳过）")
    if diverge:
        print("两通道分歧（需人工仲裁）：")
        for q, r in diverge:
            print(f"  - {q[:26]} | LCS={r}")
    else:
        print("两通道无分歧")
    return 0 if checked and ok + gap == checked and ok_b == ok else 1

if __name__ == "__main__":
    exit(main())
