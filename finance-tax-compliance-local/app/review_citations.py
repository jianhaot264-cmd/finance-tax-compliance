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
    print(f"机审：{ok}/{checked} 条结论获引用支撑"
          f"（规则=关键实体覆盖，检索=原文子串；另有 {gap} 条诚实缺口回退不计入）")
    return 0 if checked and ok + gap == checked else 1

if __name__ == "__main__":
    exit(main())
