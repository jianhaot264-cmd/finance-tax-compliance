#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""README 统计块自动生成（G9）：从 kb.json 读取真实条目数并替换标记块。
运行：python gen_metrics.py（零第三方依赖）；CI 可检查运行后 git diff 为空。"""
import json
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(BASE, ".."))


def main():
    kb = json.load(open(os.path.join(BASE, "kb.json"), encoding="utf-8"))
    n = len(kb["entries"])
    files = len(kb.get("files", []))
    server_src = open(os.path.join(BASE, "server.py"), encoding="utf-8").read()
    m = re.search(r"^RULES = \[(.*?)^\]", server_src, re.M | re.S)
    rules = len(re.findall(r'"id"\s*:', m.group(1))) if m else 0
    articles = 0
    db = os.path.join(BASE, "finance-tax-compliance.db")
    if os.path.exists(db):
        import sqlite3
        con = sqlite3.connect(db)
        try:
            articles = con.execute("SELECT COUNT(*) FROM article_text").fetchone()[0]
        except Exception:
            pass
        con.close()
    block = ("<!-- STATS:START · 由 app/gen_metrics.py 从 kb.json 自动生成，请勿手改 -->\n"
             f"**{n} 条**结构化条目 / **{files} 个主题文件** / **{rules} 条**精编问答规则 / "
             "30 张概念卡 / 30 条业务事项 / "
             f"{articles} 条逐字法条，覆盖 18 税种 + 征管稽查 + 发票 + 社保非税 + 跨境 + "
             "广东/大湾区 + 计税方法 + 复议诉讼 + 税收协定 + 会计准则 + 行业专项 + 立法跟踪 + 到期预警。\n"
             "<!-- STATS:END -->")
    path = os.path.join(ROOT, "README.md")
    text = open(path, encoding="utf-8").read()
    new, cnt = re.subn(r"<!-- STATS:START.*?<!-- STATS:END -->", block, text, flags=re.S)
    if cnt != 1:
        print("ERROR: README 统计标记缺失或重复")
        return 1
    open(path, "w", encoding="utf-8", newline="").write(new)
    print(f"README 统计块已生成：{n} 条目 / {files} 主题 / {rules} 规则 / {articles} 法条")
    return 0


if __name__ == "__main__":
    exit(main())
