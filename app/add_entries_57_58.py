#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""add_entries_57_58.py — 从 57/58 主题文件增量补录跨境条目（幂等，不触碰既有条目）。

背景：build_kb.py 全量重建会丢 enrich 字段（2026-11-16 / 11-23 两次事故），
因此新增主题一律走"解析 md → 追加结构化条目"，禁止重跑 build_kb。

字段来源全部为 md 原文，不猜测；缺失项写入 quality_flags，由审计如实统计。
"""
import json
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(BASE, ".."))
KB_PATH = os.path.join(BASE, "kb.json")
FILES = [
    ("57", "57-china-crossborder-export.md", "全国 · 跨境电商出口（中国侧）"),
    ("58", "58-us-crossborder-compliance.md", "全国 · 跨境与国际税收（美国市场）"),
]


def parse_sections(path):
    """返回 [(no, title, fields_dict)]，按 `## 57.x 标题` + 紧随字段表解析。"""
    text = open(path, encoding="utf-8").read()
    out = []
    for m in re.finditer(r"^## (\d+)\.(\d+)\s+(.+?)$", text, re.M):
        no = f"{m.group(1)}.{m.group(2)}"
        title = m.group(3).strip()
        start = m.end()
        nxt = re.search(r"^## \d+\.\d+\s", text[start:], re.M)
        body = text[start:start + nxt.start()] if nxt else text[start:]
        fields = {}
        for line in body.split("\n"):
            row = re.match(r"^\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*$", line)
            if not row:
                continue
            k, v = row.group(1), row.group(2)
            if k in ("字段", "---") or set(k) <= {"-", " "}:
                continue
            fields[k] = v
        out.append((no, title, fields))
    return out


def build_entry(file_no, category, no, title, f):
    eid = f"{file_no}-{no}"
    src = f.get("信源", "")
    urls = re.findall(r"https?://\S+", src)
    verified = f.get("核验", "")
    m = re.search(r"(20\d{2}-\d{2}-\d{2})", verified)
    flags = []
    if not f.get("依据") and not f.get("文号"):
        flags.append("missing_doc_no")
    if not f.get("公布/施行"):
        flags.append("missing_publish_effective")
    if not urls:
        flags.append("no_url_source")
    # A：≥2 条 URL 双源；B1：有依据+发文机关+核验日期（单源、未附链接）；
    # B2：缺依据或核验（如实降级）
    if len(urls) >= 2:
        tier = "A"
    elif (f.get("依据") or f.get("文号")) and f.get("发文机关") and m:
        tier = "B1"
    elif len(urls) == 1:
        tier = "B1"
    else:
        tier = "B2"
    etype = "regulation" if (f.get("依据") or f.get("文号")) else "digest"
    core = f.get("核心条款", "")
    comp = f.get("合规要点", "")
    faq = f.get("常见问法", "")
    body = "；".join(x for x in (core, comp) if x).strip()
    return {
        "id": eid, "file": file_no, "no": no,
        "heading": f"{no} {title}", "title": title,
        "status": f.get("时效性", "").strip() or "待核验",
        "category": category, "tier": tier,
        "source_file": next(p for k, p, c in FILES if k == file_no),
        "entry_type": etype,
        "doc_no": f.get("依据", "") or f.get("文号", ""),
        "issuer": f.get("发文机关", ""), "level": f.get("效力层级", ""),
        "publish_date": "", "effective_date": "", "expiry_date": "",
        "status_norm": f.get("时效性", "").strip() or "待核验",
        "scope": f.get("适用范围", ""),
        "core_clauses": core, "compliance_points": comp,
        "body_md": body or "---",
        "search_text": " ".join(x for x in (f"{no} {title}", title, core[:600], faq) if x),
        "sources": urls, "source_text": src,
        "source_count": len(urls),
        "verified_at": m.group(1) if m else "",
        "verified_note": verified,
        "quality_flags": flags,
        "fields": {
            "文号": f.get("依据", "") or f.get("文号", ""),
            "发文机关": f.get("发文机关", ""),
            "效力层级": f.get("效力层级", ""),
            "公布/施行": f.get("公布/施行", ""),
            "时效性": f.get("时效性", ""),
            "适用范围": f.get("适用范围", ""),
            "核心条款": core,
            "合规要点": comp,
            "信源": src,
            "核验": verified,
            "常见问法": faq,
        },
    }


def main():
    kb = json.load(open(KB_PATH, encoding="utf-8"))
    ids = {e["id"] for e in kb["entries"]}
    added, skipped = [], 0
    for file_no, fname, category in FILES:
        path = os.path.join(ROOT, "knowledge-base", fname)
        if not os.path.exists(path):
            print(f"跳过（文件不存在）：{fname}")
            continue
        for no, title, fields in parse_sections(path):
            eid = f"{file_no}-{no}"
            if eid in ids:
                skipped += 1
                continue
            kb["entries"].append(build_entry(file_no, category, no, title, fields))
            ids.add(eid)
            added.append(eid)
    if added:
        kb["kb_version"] = "v16.0"
        json.dump(kb, open(KB_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"追加 {len(added)} 条（跳过已存在 {skipped} 条）；总条目 {len(kb['entries'])}；版本 {kb['kb_version']}")
    if added:
        print("新增 id：", "、".join(added[:6]), "…" if len(added) > 6 else "")
    return 0


if __name__ == "__main__":
    exit(main())
