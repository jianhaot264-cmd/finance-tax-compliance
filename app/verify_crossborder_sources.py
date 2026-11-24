#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_crossborder_sources.py — 为 57/58 已核验条目写入官方 URL 并重算 tier（幂等）。

原则：只写联网核验过的真实 URL，未核验的条目保留 B1 并打 doc_no_unverified 标记。
本轮核验（2026-11-24）：
- 57.3 国家税务总局公告 2025 年第 3 号（离境即退税）：总局政策法规库原文 + 总局问答 + 解读
- 57.4 财税〔2018〕103 号（综试区无票免税）：总局原文 + 12366 答复 + 江苏税务指引
"""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
KB_PATH = os.path.join(BASE, "kb.json")

VERIFIED = {
    "57-57.1": {
        "sources": [
            "http://www.customs.gov.cn/customs/2026-01/13/article_2026041015241860378.html",
            "http://www.customs.gov.cn/customs/2026-01/13/article_2026041015241877353.html",
            "https://www.dg.gov.cn/ccpit/rcep/zx/content/post_4543548.html",
        ],
        "publish": ("多份公告分期增列：9610 见海关总署 2014 年第 12 号，1210 见 2014 年第 57 号，"
                    "9710/9810 见 2020 年第 75 号，1039 见 2019 年第 221 号"),
        "note": ("2026-11-24 联网核验：海关总署政策直通车两篇 + 东莞市政府合规指南一致；"
                 "9610「清单核放、汇总申报」、9810 海外仓、1039 单票货值上限 15 万美元均与原文相符"),
    },
    "57-57.5": {
        "sources": [
            "https://www.chinatax.gov.cn/chinatax/n810341/n810765/n4182981/201911/c5141966/content.html",
            "https://12366.chinatax.gov.cn/nszx/onlinemessage/detail?id=5f82a075e55e4417a5d1a4b7d2b1039d",
            "https://www.chinatax.gov.cn/chinatax/n810219/n810739/c5158952/content.html",
        ],
        "publish": "2019-10-26 发布，2020-01-01 起施行（国家税务总局公告 2019 年第 36 号）",
        "note": ("2026-11-24 联网核验：总局原文、12366 答复、总局报道三源一致；"
                 "应税所得率统一 4%、三项适用条件、2020-01-01 起施行均与原文相符"),
    },
    "57-57.3": {
        "sources": [
            "https://fgk.chinatax.gov.cn/zcfgk/c100012/c5238152/content.html",
            "https://www.chinatax.gov.cn/chinatax/n810356/n3010387/c5238310/content.html",
            "https://fgk.chinatax.gov.cn/zcfgk/c100015/c5238150/content.html",
        ],
        "publish": "2025-01-27 发布（国家税务总局公告 2025 年第 3 号）",
        "note": ("2026-11-24 联网核验：总局政策法规库原文、总局问答、官方解读三源一致；"
                 "9810 报关离境即可申报、未销售按「离境即退税、销售再核算」、核算期为办结次月 1 日至次年 4 月 30 日"),
    },
    "57-57.4": {
        "sources": [
            "https://www.chinatax.gov.cn/chinatax/n810341/n810765/n3359382/201809/c3937100/content.html",
            "https://12366.chinatax.gov.cn/nszx/onlinemessage/detail?id=2b0100cddb164f0f9e0e875db1edfd7b",
            "https://jiangsu.chinatax.gov.cn/art/2024/7/17/art_23436_466626.html",
        ],
        "publish": "2018-09-28 发布，2018-10-01 起执行（财税〔2018〕103 号）",
        "note": ("2026-11-24 联网核验：总局原文、12366 答复（9710/9810 是否适用）、江苏税务指引三源一致；"
                 "无票免税三条件与「综试区注册+平台登记+属地海关申报」一致"),
    },
}


def main():
    kb = json.load(open(KB_PATH, encoding="utf-8"))
    changed = []
    for e in kb["entries"]:
        if not e["id"].startswith(("57-", "58-")):
            continue
        v = VERIFIED.get(e["id"])
        if v:
            e["sources"] = v["sources"]
            e["source_count"] = len(v["sources"])
            e["source_text"] = "；".join(v["sources"])
            e["tier"] = "A" if len(v["sources"]) >= 2 else "B1"
            e["verified_at"] = "2026-11-24"
            e["verified_note"] = v["note"]
            f = e.setdefault("fields", {})
            f["公布/施行"] = v["publish"]
            f["信源"] = "；".join(v["sources"])
            f["核验"] = v["note"]
            flags = [x for x in (e.get("quality_flags") or []) if x not in ("no_url_source", "missing_publish_effective")]
            e["quality_flags"] = flags
            changed.append(e["id"])
        else:
            # 未核验：如实标记，不伪造 URL
            flags = set(e.get("quality_flags") or [])
            flags |= {"no_url_source"}
            if (e.get("fields") or {}).get("文号"):
                flags.add("doc_no_unverified")
            e["quality_flags"] = sorted(flags)
    json.dump(kb, open(KB_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    tiers = {}
    for e in kb["entries"]:
        if e["id"].startswith(("57-", "58-")):
            tiers[e["tier"]] = tiers.get(e["tier"], 0) + 1
    print(f"写入核验源：{changed}；57/58 tier 分布：{tiers}；总条目 {len(kb['entries'])}")
    return 0


if __name__ == "__main__":
    exit(main())
