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
    "58-58.2": {
        "sources": [
            "https://uscode.house.gov/us/usc/119-118/t50/s1701",
            "https://uscode.house.gov/us/usc/119-124/t19/s2132/",
        ],
        "publish": "50 U.S.C. §1701（IEEPA 紧急状态授权）、19 U.S.C. §2132（1974 年贸易法第 122 条国际收支授权）",
        "note": ("2026-11-29 联网核验：美国法典官网 §1701 与 §2132 原文；"
                 "§1701 须先宣布国家紧急状态方可行使 1702 授权；"
                 "§2132 临时附加税上限 15%、最长 150 天，可经国会延长"),
    },
    "58-58.3": {
        "sources": [
            "https://uscode.house.gov/us/usc/119-134/t19/s2411/",
            "https://ustr.gov/node/9549",
            "https://ustr.gov/sites/default/files/files/Issue_Areas/Enforcement/Section%20301/Published%20Phase%20One%20Initiation%20Notice.pdf",
        ],
        "publish": "19 U.S.C. §2411（第 301 条授权）；USTR 调查与清单以联邦公报公告为准",
        "note": ("2026-11-29 联网核验：§2411 原文（(a) 强制行动 / (b) 裁量行动 / (c) 权限范围）"
                 "与 USTR 官方 301 事实页、联邦公报调查通知 PDF；历史清单 1-4 分批加征 25%"),
    },
    "58-58.21": {
        "sources": [
            "https://uscode.house.gov/us/usc/119-134/t19/s1641/",
            "https://www.govinfo.gov/content/pkg/CFR-2024-title19-vol1/pdf/CFR-2024-title19-vol1-part111.pdf",
        ],
        "publish": "19 U.S.C. §1641（报关行许可）、19 CFR Part 111（报关行规则，GPO 汇编 2024 版）",
        "note": ("2026-11-29 联网核验：§1641 原文（持牌要求、全国许可、无照经营每笔罚则上限 1 万美元）"
                 "与 GPO 官方 CFR 第 19 篇第 111 部分 PDF（285KB 真实文本）；"
                 "eCFR 对自动化访问有限制，故采用 GPO 汇编版；IOR 责任另见 19 CFR Part 101"),
    },
    "58-58.5": {
        "sources": [
            "https://uscode.house.gov/us/usc/119-118/t19/s1401a/",
            "https://uscode.house.gov/us/usc/119-124/t19/s1500/",
        ],
        "publish": "19 U.S.C. §1401a（估价方法序位）、§1500（完税估价与归类清算）；HTSUS 及 GRI 见 USITC",
        "note": ("2026-11-24 联网核验：§1401a(a) 六种估价方法序位（成交价→相同→类似→倒扣→计算→兜底）与"
                 "§1500 完税估价/归类/清算程序原文；HTS 归类总规则（GRI）见 USITC 官网 HTSUS 现行版"),
    },
    "58-58.15": {
        "sources": [
            "https://uscode.house.gov/us/usc/119-121/t26/s1059A/",
            "https://www.chinatax.gov.cn/chinatax/n810341/n810770/c1153055/5026996/files/03aaedd5d7174d9c927e7a6a",
        ],
        "publish": "26 U.S.C. §482（转让定价）、§1059A（关联方进口成本上限）；中美协定第 9 条",
        "note": ("2026-11-24 联网核验：§1059A 原文明确以 §482 关联方定义为前提，并限制关联进口的税基/存货成本"
                 "不得超过海关估价；协定第 9 条（关联企业）见总局协定库；具体调整方法见 26 CFR 1.482 与OECD 指南"),
    },
    "58-58.4": {
        "sources": [
            "https://www.cbp.gov/sites/default/files/2026-10/26_1021_vol_60_no_33_complete.pdf",
            "https://www.govinfo.gov/content/pkg/FR-2025-09-02/pdf/2025-16802.pdf",
        ],
        "publish": "CBP 国际邮政货物申报临时最终规则（2026-06-24 发布）；EO 14324 实施通知（FR 2025-09-02）",
        "note": ("2026-11-24 核验：CBP 海关公报（2026-10）详述现行邮政非正式入境流程——"
                 "IMD worksheet 需产品归类等数据元素、次月第 7 日到期、多数邮政件在报关单提交前自动放行；"
                 "与联邦公报 EO 14324 实施通知（邮政 10% 税率与生效日）互为印证"),
    },
    "58-58.20": {
        "sources": [
            "https://www.chinatax.gov.cn/chinatax/n810341/n810770/c1153055/5026996/files/03aaedd5d7174d9c927e7a6a",
            "https://www.chinatax.gov.cn/n810341/n810770/common_list_ssty.html",
        ],
        "publish": "中美税收协定第 23 条（消除双重征税）；《企业所得税法》第 23–24 条",
        "note": ("2026-11-24 核验到总局税收协定库与协定一览表（与 42-42.7 同源）；"
                 "抵免与 MAP 以协定第 23、25 条为准，具体计算需结合境外所得抵免规定"),
    },
    "58-58.16": {
        "sources": [
            "https://uscode.house.gov/us/usc/t19/s1671/",
            "https://uscode.house.gov/us/usc/119-124/t19/s1673/",
        ],
        "publish": "19 U.S.C. §1671（反补贴税）、§1673（反倾销税）；调查由 DOC 与 ITC 分工",
        "note": ("2026-11-24 联网核验：美国法典官网 §1671（补贴+损害两要件）与 §1673（低于公平价值+损害）原文；"
                 "跨境电商小包同样适用 AD/CVD，且 AD/CVD 商品不享 de minimis 豁免"),
    },
    "58-58.19": {
        "sources": [
            "https://uscode.house.gov/us/usc/119-134/t19/s1313/",
            "https://uscode.house.gov/us/usc/119-136/t19/s1558/",
        ],
        "publish": "19 U.S.C. §1313（drawback）、§1558（放行后不再退免）；19 CFR Part 190 为实施细则",
        "note": ("2026-11-24 联网核验：美国法典官网 §1313 原文（含 (b)(1) 替代退税 5 年期限）与 §1558 原文；"
                 "URL 含公法版本段（119-134/119-136），以 uscode.house.gov 当前版为准；19 CFR 190 细则需另核 eCFR"),
    },
    "58-58.13": {
        "sources": [
            "https://uscode.house.gov/us/usc/119-118/t26/s1441/",
            "https://uscode.house.gov/us/usc/119-118/t26/s871/",
        ],
        "publish": "26 U.S.C. §1441（扣缴义务）、§871（非居民个人税）；协定待遇见中美协定",
        "note": ("2026-11-24 联网核验：美国法典官网 §1441 原文（(a) 一般扣缴 30%、(c)(1) ECI 例外）与 §871 原文"
                 "（(a) 30% FDAP、(b) ECI 累进）；W-8BEN/W-8BEN-E 为申报凭证，协定优惠须满足居民/受益所有人/LOB 条件"),
    },
    "58-58.12": {
        "sources": [
            "https://uscode.house.gov/us/usc/119-118/t26/s871/",
            "https://uscode.house.gov/us/usc/119-120/t26/s872/",
        ],
        "publish": "26 U.S.C. §871/§872/§882/§864（ECI 与外国公司税负）；申报表 1120-F",
        "note": ("2026-11-24 联网核验：美国法典官网 §871（(b) ECI 按累进税率）、§872（(a) 毛所得范围）原文；"
                 "ETBUS（是否在美国从事贸易或业务）与 ECI 判定见 §864 与财政部条例，需按原文逐条对照"),
    },
    "58-58.23": {
        "sources": [
            "https://uscode.house.gov/us/usc/119-118/t26/s1441/",
            "https://uscode.house.gov/us/usc/119-118/t26/s871/",
        ],
        "publish": "26 U.S.C. §871/§881/§1441（跨境资金回流的联邦税负）",
        "note": ("2026-11-24 联网核验：§1441 扣缴与 §871 非居民税负原文；"
                 "回流路径（股息/利息/特许权/服务费）适用税率与协定待遇不同，§881 分支需另核原文"),
    },
    "57-57.13": {
        "sources": [
            "https://www.gov.cn/gongbao/content/2016/content_5041555.htm",
            "https://www.saac.gov.cn/daj/bmgz/201512/49f6b5b209524c8480794a3fbe388d43/files/fc74e63309eb4fe9b2ed621427e794d3.pdf",
        ],
        "publish": "2015-12-11 发布，2016-01-01 起施行（财政部 国家档案局令第 79 号）",
        "doc_no": "财政部 国家档案局令第 79 号《会计档案管理办法》",
        "note": ("2026-11-24 联网核验：国务院公报全文与国家档案局原文一致；"
                 "保管期限分永久与定期（10 年/30 年）：原始凭证、记账凭证、总账/明细账/日记账 30 年，"
                 "月/季/半年财务报告 10 年，年度财务报告永久，银行对账单与纳税申报表 10 年"),
    },
    "57-57.16": {
        "sources": [
            "https://www.gov.cn/zhengce/zhengceku/202507/content_7032925.htm",
            "https://www.gov.cn/zhengce/202507/content_7032928.htm",
            "https://znhd.neimenggu.chinatax.gov.cn:8443/znhdzsknsrd/detail?id=637871",
        ],
        "publish": "2025-07 发布，2025-10-01 起施行（国家税务总局公告 2025 年第 17 号第七条）",
        "doc_no": "国家税务总局公告 2025 年第 17 号《关于优化企业所得税预缴纳税申报有关事项的公告》第七条",
        "note": ("2026-11-24 联网核验：政策库全文、官方解读（含两个案例）、内蒙古税务知识库一致；"
                 "代理出口（含市场采购 1039、外贸综合服务）预缴时须同步报送实际委托出口方基础信息与出口金额；"
                 "未准确报送的按自营方式由该企业承担相应出口金额的企业所得税；实际委托出口方指实际生产销售单位"),
    },
    "57-57.20": {
        "sources": [
            "https://www.chinatax.gov.cn/chinatax/n810341/n810770/c1153055/5026996/files/03aaedd5d7174d9c927e7a6a",
            "https://www.chinatax.gov.cn/n810341/n810770/common_list_ssty.html",
        ],
        "publish": "税收协定常设机构条款（以中美协定第 5 条为代表）；美国侧见 IRC § 864/§ 882",
        "note": ("2026-11-24 核验到总局税收协定库与其协定一览表（与 42-42.7 同源）；"
                 "常设机构判定以协定第 5 条为准，境外仓储是否构成 PE 需按「固定场所+经常性+营业活动」三要件判断；"
                 "美国侧 IRC 条款需按 IRS 原文复核后使用"),
    },
    "57-57.21": {
        "sources": [
            "https://www.chinatax.gov.cn/chinatax/n810341/n810770/c1153055/5026996/files/03aaedd5d7174d9c927e7a6a",
            "https://www.chinatax.gov.cn/n810341/n810770/common_list_ssty.html",
        ],
        "publish": "内地与香港税收安排、中新税收协定（总局协定库）",
        "note": ("2026-11-24 核验到总局税收协定库与协定一览表（与 42-42.7 同源）；"
                 "中间层架构的税务要点须结合协定受益所有人、CFC 规则与居民身份判定综合判断，个案差异大"),
    },
    "57-57.19": {
        "sources": [
            "https://www.chinatax.gov.cn/chinatax/n810214/n810641/n2985871/n2985913/n2986135/c2993452/content.html",
            "https://hainan.chinatax.gov.cn/xxgk_6_1/13151289.html",
            "https://12366.chinatax.gov.cn/fwtz/print?bh=0000000002016072200009&iszs=1",
        ],
        "publish": "2016-07-13 发布，2016-09-01 起施行（国家税务总局公告 2016 年第 46 号）",
        "note": ("2026-11-24 联网核验：总局原文、海南税务、12366 三源一致；"
                 "四类评定标准（净资产/纳税信用 A 或 B/海关认证/外汇 A）、办结时限 5/10/15/20 个工作日与原文相符"),
    },
    "57-57.18": {
        "sources": [
            "http://www.customs.gov.cn/customs/fileDir/resource/cms/article/302267/3183138/2020070916174440379.doc",
            "https://www.mofcom.gov.cn/cms_files/filemanager/1077459795/attach/20239/20200703160927113.pdf",
            "http://nanning.customs.gov.cn/guangzhou_customs/2020-07/03/article_2026063012323717934.html",
        ],
        "publish": "2020-06-12 发布，2020-07-01 起试点（海关总署公告 2020 年第 75 号）",
        "note": ("2026-11-24 联网核验：海关总署原文、商务部文告全文、广州海关落地报道一致；"
                 "9710/9810 定义、10 个直属海关试点、综试区内 5000 元以下不涉证不涉检不涉税简化申报均相符"),
    },
    "57-57.11": {
        "sources": [
            "https://www.gov.cn/gongbao/content/2019/content_5428473.htm",
            "https://www.gov.cn/zhengce/zhengceku/2019-10/26/content_5445324.htm",
            "https://www.safe.gov.cn/xiamen/file/file/20210610/5194fa0960254822b2f4794752a6645e.pdf",
        ],
        "publish": "2019-04-29 发布（汇发〔2019〕13 号），自发布之日起施行",
        "note": ("2026-11-24 联网核验：国务院公报、政策库原文、外汇局货物贸易问答一致；"
                 "支付机构名录登记、单笔 5 万美元上限、年度 20 万美元以下小微跨境电商可免名录登记均相符"),
    },
    "57-57.12": {
        "sources": [
            "http://gansu.chinatax.gov.cn/art/2026/10/12/art_648_479654.html",
            "http://www.124.gov.cn/yasf/202511/t4795413.shtml",
            "https://hxqfy.tjcourt.gov.cn/article/detail/2022/03/id/6600232.shtml",
        ],
        "publish": "《税收征收管理法》第六十六条；《刑法》第二百零四条（现行有效）",
        "note": ("2026-11-24 联网核验：甘肃税务（中国税务报）、湖北法治网、天津法院三源一致；"
                 "征管法 66 条（追缴+1~5 倍罚款+停办退税）与刑法 204 条（数额较大 5 年以下、巨大 5–10 年、特别巨大 10 年以上至无期）相符；"
                 "另注：总局 2026 年第 5 号公告已明确停办期限分档（<10 万半年至 1 年 … 500 万以上 2–3 年）"),
    },
    "57-57.7": {
        "sources": [
            "https://gss.mof.gov.cn/gzdt/zhengcefabu/202602/t20260209_3983561.htm",
            "https://www.gov.cn/lianbo/202602/content_7057577.htm",
            "http://www.customs.gov.cn/customs/2026-03/13/article_2026031314082681779.html",
        ],
        "publish": "2026-02-06 发布，执行期 2026-01-01 至 2027-12-31（财政部 海关总署 税务总局公告 2026 年第 16 号）",
        "doc_no": "财政部 海关总署 税务总局公告 2026 年第 16 号（延续 2023 年第 4 号、第 34 号）",
        "status": "现行有效",
        "note": ("2026-11-24 联网核验：财政部关税司原文、中国政府网、海关总署解读三源一致；"
                 "1210/9610/9710/9810 项下出口、6 个月内原状退运（不含食品）免征进口关税与进口环节增值税/消费税、"
                 "出口关税退还；已退税须先补缴并凭《出口货物已补税/未退税证明》办理；"
                 "另：海关总署已全国推广 9610 跨关区退货（原 2024 年第 167 号试点）"),
    },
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
            if v.get("doc_no"):
                e["doc_no"] = v["doc_no"]
                f["文号"] = v["doc_no"]
            if v.get("status"):
                e["status_norm"] = v["status"]
                e["status"] = v["status"]
                f["时效性"] = v["status"]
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
