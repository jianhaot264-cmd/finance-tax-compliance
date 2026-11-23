#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""构建语料共现语义图（词 -> 相关词），供结论句的语义重排使用。

做法：jieba 分词（标题 + 常见问法 + 核心条款）→ 词级共现 → PMI 筛选。
产出 semantic_map.json，运行时纯字典 + 子串匹配，不依赖 jieba、模型或第三方库。
"""
import json
import math
import os
import re
from collections import defaultdict

import jieba

jieba.setLogLevel(60)

APP = os.path.dirname(os.path.abspath(__file__))
KB_PATH = os.path.join(APP, "kb.json")
OUT = os.path.join(APP, "semantic_map.json")

# 功能词/泛词：不参与语义图（对区分主题无贡献）
STOP = {
    "什么", "怎么", "如何", "哪些", "多少", "可以", "需要", "是否", "以及", "并且",
    "我们", "你们", "他们", "这个", "那个", "一个", "没有", "不是", "就是", "还是",
    "问题", "情况", "相关", "进行", "如果", "因为", "所以", "但是", "而且", "或者",
    "时候", "怎样", "为何", "几个", "一下", "能否", "可不", "这类", "有关", "属于",
    "包括", "按照", "根据", "对于", "关于", "其中", "以上", "以下", "如何", "怎样",
    "规定", "要求", "处理", "办法", "方式", "内容", "事项", "情形", "标准",
}


def words(text):
    t = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", " ", str(text or ""))
    out = set()
    for w in jieba.cut(t):
        w = w.strip()
        if len(w) < 2 or w in STOP:
            continue
        if re.fullmatch(r"\d+", w):
            continue
        out.add(w)
    return out


def main():
    entries = json.load(open(KB_PATH, encoding="utf-8"))["entries"]
    docs = {}
    for e in entries:
        f = e.get("fields") or {}
        blob = " ".join([str(e.get("title", "")), str(f.get("常见问法", ""))])
        ws = words(blob)
        if ws:
            docs[e["id"]] = ws
    n = len(docs)
    df = defaultdict(int)
    for ws in docs.values():
        for w in ws:
            df[w] += 1
    cand = {w for w, c in df.items() if 2 <= c <= 30}
    print(f"条目 {n} | 词表 {len(df)} | 候选 {len(cand)}")

    pair = defaultdict(int)
    for ws in docs.values():
        small = sorted(ws & cand)
        for i in range(len(small)):
            for j in range(i + 1, len(small)):
                pair[(small[i], small[j])] += 1

    rel = defaultdict(list)
    for (a, b), c in pair.items():
        if c < 2:
            continue
        pmi = math.log((c * n) / (df[a] * df[b]) + 1e-9)
        if pmi < 1.5:
            continue
        rel[a].append((pmi, b))
        rel[b].append((pmi, a))

    out = {}
    for w, lst in rel.items():
        lst.sort(reverse=True)
        out[w] = [x for _, x in lst[:5]]
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"语义图 {len(out)} 词 / {sum(len(v) for v in out.values())} 边 / "
          f"{os.path.getsize(OUT)/1024:.0f} KB")
    for k in ["关税编码", "归类", "零申报", "无票免税", "海外仓", "买单出口", "销售税"]:
        if k in out:
            print(f"  {k} -> {out[k]}")


if __name__ == "__main__":
    main()
