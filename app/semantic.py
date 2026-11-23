#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""语义重排运行时（纯标准库）。

用法：
    from semantic import expand
    expand("HTS编码怎么归类")  ->  ["十位", "HTSUS", "GRI", "原产地", ...]

原理：启动时加载 build_semantic.py 产出的词共现图（PMI），
查询时用子串匹配找出问题里出现的词，取其在语料中强关联的词作为语义扩展，
用于给「含语义相关词」的候选句加权。图缺失时静默降级为空，不影响主流程。
"""
import json
import os

_MAP = None
_MAX_EXPAND = 6


def _load():
    global _MAP
    if _MAP is not None:
        return _MAP
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "semantic_map.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            _MAP = json.load(f)
    except Exception:
        _MAP = {}
    return _MAP


def expand(q, limit=_MAX_EXPAND):
    """返回与问题语义相关的扩展词（不含问题本身已有的词）。"""
    m = _load()
    if not m or not q:
        return []
    out, seen = [], set()
    # 长词优先：避免「归类」先命中而漏掉「关税编码」这类具体词
    for key in sorted(m, key=len, reverse=True):
        if len(key) < 2 or key not in q:
            continue
        for w in m.get(key, []):
            if w in q or w in seen:
                continue
            seen.add(w)
            out.append(w)
            if len(out) >= limit:
                return out
    return out


def size():
    return len(_load())
