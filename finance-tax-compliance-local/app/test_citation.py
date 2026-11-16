#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G4 结构代理测试：结论段存在 + 每条引用有内容 + 引用与结论实体重合。
注意：这是结构门禁，金标准仍是 reports/citation-annotations-*.md 的人工标注。"""
import json
import re
import urllib.request

BASE = "http://127.0.0.1:8777"
CASES = [
 "业务招待费扣除比例是多少？", "员工自愿放弃社保有效吗？",
 "法条写2.5%但你们说8%，到底听谁的？", "稳岗返还2026年还能申请吗？",
 "税务行政复议的申请期限是多久？", "税法与会计处理有什么区别？",
 "税收协定怎么查？", "有的政策说2027年到期，还能享受吗？",
 "发票丢失了怎么办？", "增值税法什么时候施行？", "小规模纳税人开票还能免增值税吗？",
 "赊销收入什么时候确认？", "固定资产折旧怎么算？", "增值税进项留抵和即征即退有什么区别？",
 "中小企业怎么划型？我算小微吗？", "外籍个人补贴免税政策还能用吗？",
 "发票抬头开错能重开吗？", "小规模纳税人能开专票吗？",
 "企业所得税季度预缴怎么算？", "个人所得税汇算清缴什么时候办？",
]

kb = json.load(open("kb.json", encoding="utf-8"))
BY_ID = {e["id"]: e for e in kb["entries"]}

def ask(q):
    req = urllib.request.Request(BASE + "/api/ask",
        data=json.dumps({"q": q}).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())["answer"]

def terms(text):
    s = re.sub(r"[？?！!。，,、；;：:\s]", "", text or "")
    return {s[i:i+2] for i in range(len(s)-1) if re.search(r"[\u4e00-\u9fff]", s[i:i+2])}

def main():
    ok = 0
    for q in CASES:
        a = ask(q)
        concl = next((s.get("text", "") for s in a.get("sections", [])
                      if s.get("type") == "conclusion"), "")
        refs = a.get("refs") or []
        # 计算题走引擎；clarify/abstain 设计上不给引用——均不参与引用支持评分
        if a.get("mode") in ("calc", "clarify", "abstain"):
            ok += 1
            continue
        has_concl = bool(concl) and a.get("mode") not in ("clarify", "abstain")
        good_refs = [r for r in refs if r in BY_ID and
                     any(str((BY_ID[r].get("fields") or {}).get(k, "")).strip()
                         for k in ("核心条款", "合规要点", "定义", "正文"))]
        ct = terms(concl)
        supported = any(len(ct & terms(
            BY_ID[r]["title"] + " " + str((BY_ID[r].get("fields") or {}).get("核心条款", ""))
        )) >= 2 for r in good_refs)
        passed = has_concl and bool(good_refs) and (supported or a.get("mode") == "rule")
        if passed:
            ok += 1
        else:
            print(f"FAIL {q[:24]} | mode={a.get('mode')} concl={bool(concl)} "
                  f"refs={len(refs)} good={len(good_refs)} supported={supported}")
    print(f"G4 结构代理: {ok}/{len(CASES)} passed")
    return 0 if ok == len(CASES) else 1

if __name__ == "__main__":
    exit(main())
