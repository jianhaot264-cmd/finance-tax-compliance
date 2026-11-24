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
    "57-57.15": {
        "sources": [
            "https://fgk.chinatax.gov.cn/eng/c102962/c102967/c102998/c103018/c5246322/content.html",
            "https://hainan.chinatax.gov.cn/xxgk_6_1/26158209.html",
            "https://12366.chinatax.gov.cn/bsznBLH/print?bh=fad4be5ee1cb43d5b9d3b91e443575bd",
        ],
        "publish": "国务院令第 810 号（2025-06-20 公布并施行）；配套总局公告 2025 年第 15 号",
        "note": ("2026-11-24 联网核验：总局法规库 810 号令全文、海南税务 15 号公告全文、12366 办税指南一致；"
                 "报送时间（30 日内报基本信息、季度终了次月报身份与收入）、渠道（电子税务局/接口直连）、"
                 "首次报送 2025-07-01 至 07-30 与 2025-10-01 至 10-31 均与原文相符"),
    },
    "57-57.8": {
        "sources": [
            "https://images.mofcom.gov.cn/bgt/201606/20160606145534433.pdf",
            "https://shanghai.chinatax.gov.cn/gate/big5/shanghai.chinatax.gov.cn/tax/zcfw/zcfgk/jckss/201604/t422819.html",
            "http://www.customs.gov.cn/eportal/ui?pageId=374112&msgDataId=9a88c857124445559e11f34984981d7b",
        ],
        "publish": "2016-03-24 发布，2016-04-08 起执行（财关税〔2016〕18 号）；限值经财关税〔2018〕49 号调整",
        "note": ("2026-11-24 联网核验：商务部文告原文、上海税务原文、海关总署答复一致；"
                 "限值已由 49 号文提至单次 5000 元/年度 26000 元，条目内容与之一致"),
    },
    "57-57.10": {
        "sources": [
            "https://www.chinatax.gov.cn/chinatax/c102449/c5239196/content.html",
            "https://xizang.chinatax.gov.cn/art/2017/11/21/art_5347_228760.html",
            "https://12366.chinatax.gov.cn/nszx/onlinemessage/detail?id=3a5f66ed06b3450d98cd4e2e8cf9e927",
        ],
        "publish": "财税〔2016〕36 号附件 4，2016-05-01 起执行",
        "note": ("2026-11-24 联网核验：总局问答、西藏税务、12366 答复三源一致；"
                 "附件 4 第一条零税率 9 项、第二条免税 8 类（含向境外单位提供完全在境外消费的服务与无形资产）"),
    },
    "57-57.14": {
        "sources": [
            "https://www.chinatax.gov.cn/chinatax/c102449/c5239196/content.html",
            "https://xizang.chinatax.gov.cn/art/2017/11/21/art_5347_228760.html",
            "https://www.gov.cn/gongbao/content/2012/content_2245516.htm",
        ],
        "publish": "36 号附件 4（2016-05-01 起）与财税〔2012〕39 号并行",
        "note": ("2026-11-24 联网核验：36 号附件 4 区分零税率/免税两组清单；"
                 "总局公告 2012 年第 24 号第二条明确退（免）税范围与计算按 39 号执行，两者边界可交叉印证"),
    },
    "57-57.17": {
        "sources": [
            "https://www.chinatax.gov.cn/chinatax/n810341/n810765/n3359382/201809/c3937100/content.html",
            "https://www.chinatax.gov.cn/chinatax/n810341/n810765/n4182981/201911/c5141966/content.html",
            "https://12366.chinatax.gov.cn/nszx/onlinemessage/detail?id=2b0100cddb164f0f9e0e875db1edfd7b",
        ],
        "publish": "综试区政策：财税〔2018〕103 号（2018-10-01 起）与总局公告 2019 年第 36 号（2020-01-01 起）",
        "note": ("2026-11-24 联网核验：103 号原文（综试区注册+平台登记+属地海关申报三条件）与 36 号公告（4% 应税所得率）"
                 "及 12366 适用性答复一致；区内外差异以是否满足三条件为准"),
    },
    "57-57.9": {
        "sources": [
            "https://www.dg.gov.cn/ccpit/rcep/zx/content/post_4543548.html",
            "http://www.customs.gov.cn/customs/2026-01/13/article_2026041015241860378.html",
        ],
        "publish": "市场采购贸易监管方式代码 1039（海关总署 2019 年第 221 号公告）",
        "note": ("2026-11-24 联网核验：东莞市政府合规指南与海关总署政策直通车一致；"
                 "1039 单票货值上限 15 万美元、免征增值税、申报流程简化"),
    },
    "57-57.2": {
        "sources": [
            "https://www.gov.cn/gongbao/content/2012/content_2245516.htm",
            "https://hainan.chinatax.gov.cn/lawlibrary/zh/24850.jhtml",
        ],
        "publish": "2012-06-14 发布（国家税务总局公告 2012 年第 24 号）",
        "note": ("2026-11-24 联网核验：中国政府网公报与海南税务法规库一致；"
                 "办法第二条规定退（免）税/免税适用范围与计算按财税〔2012〕39 号执行"),
    },
    "57-57.6": {
        "sources": [
            "https://www.gov.cn/gongbao/content/2012/content_2245516.htm",
            "https://hainan.chinatax.gov.cn/lawlibrary/zh/24850.jhtml",
            "https://chongqing.chinatax.gov.cn/cqtax/zcwj/rdwd/zzs/201908/t20190820_293338.html",
        ],
        "publish": "2012-06-14 发布（国家税务总局公告 2012 年第 24 号，第九条申报期限）",
        "note": ("2026-11-24 联网核验：公报原文、海南法规库、重庆税务问答一致；"
                 "免税申报为业务发生次月（按季为次季度）申报期内办理，单证留存备查"),
    },
    "58-58.1": {
        "sources": [
            "https://www.cbp.gov/sites/default/files/2026-10/26_1021_vol_60_no_33_complete.pdf",
            "https://www.govinfo.gov/content/pkg/FR-2025-09-02/pdf/2025-16802.pdf",
            "https://www.cbp.gov/sites/default/files/2026-07/260708_bulletin_vol_60_no_18.pdf",
        ],
        "publish": ("2025-07-30 第 14324 号行政令暂停，2025-08-29 生效；2026-02-20 第 14388 号行政令继续暂停；"
                    "2027-07-01 起法定废除（OBBBA）"),
        "note": ("2026-11-24 联网核验：CBP 海关公报综述、联邦公报实施通知、CBP 暂停规则三源一致；"
                 "时间线：立法定 2027-07-01 终止 → EO14324 提前暂停（2025-08-29）→ EO14388 延续并设邮政 10% → "
                 "2026-06-24 邮政非正式入境新规"),
    },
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
