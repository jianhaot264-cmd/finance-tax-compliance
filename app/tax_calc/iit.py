#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
iit.py — 个人所得税确定性计算
==============================

口径来源（SNAPSHOT 核验）：
  - 《中华人民共和国个人所得税法》（2018 年第七次修正）及实施条例
  - 财政部 税务总局公告 2023 年第 30 号（年终奖单独计税，至 2027-12-31）
  - 国家税务总局公告 2018 年第 61 号（累计预扣预缴法）
  - 国发〔2023〕13 号（专项附加扣除提标：3 岁以下婴幼儿 2000 元/月/孩、
    子女教育 2000 元/月/孩、赡养老人 3000 元/月）

【红线】纯函数；七级/五级税率表为法定附表，改动须更新 SNAPSHOT。
"""

from decimal import Decimal

from . import CalcResult, _basis, money

D = Decimal

# 综合所得年度税率表（七级，累计预扣法专用——法定附表，速算扣除数为年度值）
BRACKET_ANNUAL = [
    (D("36000"), D("0.03"), D("0")),
    (D("144000"), D("0.10"), D("2520")),
    (D("300000"), D("0.20"), D("16920")),
    (D("420000"), D("0.25"), D("31920")),
    (D("660000"), D("0.30"), D("52920")),
    (D("960000"), D("0.35"), D("85920")),
    (None, D("0.45"), D("181920")),
]
# 月度换算/年终奖换算表（仅用于奖金÷12查表，不得用于累计预扣）
BRACKET_MONTHLY = [
    (D("3000"), D("0.03"), D("0")),
    (D("12000"), D("0.10"), D("210")),
    (D("25000"), D("0.20"), D("1410")),
    (D("35000"), D("0.25"), D("2660")),
    (D("55000"), D("0.30"), D("4410")),
    (D("80000"), D("0.35"), D("7160")),
    (None, D("0.45"), D("15160")),
]
# 年终奖单独计税换算月度税率表
BRACKET_BONUS = BRACKET_MONTHLY
# 经营所得五级超额累进（年度）
BRACKET_BIZ = [
    (D("30000"), D("0.05"), D("0")),
    (D("90000"), D("0.10"), D("1500")),
    (D("300000"), D("0.20"), D("10500")),
    (D("500000"), D("0.30"), D("40500")),
    (None, D("0.35"), D("65500")),
]

BASIS_LAW = _basis("《中华人民共和国个人所得税法》", "第三条、第六条", "2019-01-01")
BASIS_PREPAY = _basis("国家税务总局公告 2018 年第 61 号", "累计预扣预缴法", "2019-01-01")
BASIS_BONUS = _basis("财政部 税务总局公告 2023 年第 30 号", "全年一次性奖金单独计税", "2023-01-01 至 2027-12-31")
BASIS_BIZ = _basis("《中华人民共和国个人所得税法》", "第三条（经营所得五级）", "2019-01-01")
BASIS_SPECIAL = _basis("国发〔2023〕13 号", "专项附加扣除标准", "2023-01-01")

SPECIAL_DEDUCTIONS = {
    "3岁以下婴幼儿照护": D("2000"), "子女教育": D("2000"),
    "继续教育": D("400"), "住房贷款利息": D("1000"),
    "住房租金": D("1500"), "赡养老人": D("3000"),
    "大病医疗": D("0"),   # 据实扣除，不设固定额
}


def _bracket(taxable, table):
    for cap, rate, quick in table:
        if cap is None or taxable <= cap:
            return rate, quick
    return table[-1][1], table[-1][2]


def iit_comprehensive(salary, months_paid=1, social_insurance=0,
                      special_deduction=0, other_deduction=0,
                      threshold=5000):
    """综合所得（工资薪金）累计预扣预缴。

    salary            本年度累计工资收入（元）；months_paid=1 时即当月工资
    social_insurance  累计个人负担的三险一金（元）
    special_deduction 累计专项附加扣除（元）
    threshold         每月减除费用 5000
    """
    salary = D(str(salary))
    si = D(str(social_insurance))
    sd = D(str(special_deduction))
    od = D(str(other_deduction))
    mp = max(int(months_paid), 1)
    if salary < 0:
        return CalcResult.fail("iit.comprehensive", "收入不能为负")
    cum_threshold = D(str(threshold)) * mp
    taxable = salary - cum_threshold - si - sd - od
    steps = [
        {"label": f"累计收入（{mp} 个月）", "expr": f"{salary}", "value": salary},
        {"label": f"累计减除费用 5000×{mp}", "expr": f"− {cum_threshold}", "value": -cum_threshold},
        {"label": "累计三险一金", "expr": f"− {si}", "value": -si},
        {"label": "累计专项附加扣除", "expr": f"− {sd}", "value": -sd},
    ]
    if od > 0:
        steps.append({"label": "累计其他扣除", "expr": f"− {od}", "value": -od})
    if taxable <= 0:
        steps.append({"label": "累计应纳税所得额 ≤ 0，本期不预缴", "expr": f"{taxable} ≤ 0", "value": D(0)})
        return CalcResult(
            "iit.comprehensive", D(0),
            formula=f"累计应纳税所得额 {taxable} ≤ 0，本期无需预缴",
            steps=steps,
            basis=[BASIS_LAW, BASIS_PREPAY],
            caveats=["累计应纳税所得额为负时不退不补，结转以后月份累计计算",
                     "本公式为工资薪金累计预扣法；劳务报酬/稿酬/特许权使用费另有预扣率"],
            params={"salary": str(salary), "months_paid": mp},
        )
    # P0-B：综合所得累计预扣必须用「年度税率表」（法定七级），
    # 原实现误用月度表，24 万累计被套 45% 档得到 65,840（应为 19,080）。
    rate, quick = _bracket(taxable, BRACKET_ANNUAL)
    tax = money(taxable * rate - quick)
    if tax < 0:
        tax = D(0)
    steps.append({"label": f"累计应纳税所得额", "expr": f"{taxable}", "value": taxable})
    steps.append({"label": f"适用税率 {rate * 100}%、速算扣除数 {quick}",
                  "expr": f"{taxable} × {rate} − {quick}", "value": tax})
    return CalcResult(
        "iit.comprehensive", tax,
        formula=f"（{salary} − {cum_threshold} − {si} − {sd}）× {rate * 100}% − {quick} = {tax}"
                f"（累计预扣法 · 年度税率表）",
        steps=steps,
        basis=[BASIS_LAW, BASIS_PREPAY],
        caveats=["口径：累计预扣法（国家税务总局公告 2018 年第 61 号）+ 综合所得年度税率表；"
                 "本结果为累计应预缴，本期应预缴 = 累计应预缴 − 累计已预缴（本工具按已预缴 0 处理）",
                 "月度税率表仅用于全年一次性奖金换算，不能用于累计预扣；"
                 "三者口径不同：年度综合所得应纳税额 / 累计预扣 / 全年平均月税",
                 "专项附加扣除标准：婴幼儿照护/子女教育 2000 元/月/孩、赡养老人 3000 元/月、"
                 "住房贷款利息 1000 元/月、住房租金 1500 元/月（以主要工作城市为准）",
                 "年度终了后 3 月 1 日至 6 月 30 日办理汇算清缴，多退少补"],
        params={"salary": str(salary), "months_paid": mp, "social_insurance": str(si),
                "special_deduction": str(sd), "threshold": threshold,
                "口径": "累计预扣（年度税率表）"},
    )


def iit_annual_bonus(bonus):
    """全年一次性奖金单独计税：奖金 ÷ 12 查月度税率表，再按该税率计税。

    （财政部 税务总局公告 2023 年第 30 号，执行至 2027-12-31）
    """
    bonus = D(str(bonus))
    if bonus <= 0:
        return CalcResult.fail("iit.bonus", "奖金金额须大于 0")
    monthly = bonus / D(12)
    rate, quick = _bracket(monthly, BRACKET_BONUS)
    tax = money(bonus * rate - quick)
    return CalcResult(
        "iit.bonus", tax,
        formula=f"{bonus} × {rate * 100}% − {quick} = {tax}（换算月均 {money(monthly)} 查表）",
        steps=[
            {"label": "月均换算", "expr": f"{bonus} ÷ 12", "value": money(monthly)},
            {"label": f"查月度税率表得 {rate * 100}%、速算扣除 {quick}", "expr": f"换算 {money(monthly)}",
             "value": rate},
            {"label": "应纳税额", "expr": f"{bonus} × {rate} − {quick}", "value": tax},
        ],
        basis=[BASIS_BONUS],
        caveats=["单独计税政策执行至 2027-12-31；此后是否延续须核对官方公告",
                 "每个纳税人在一个纳税年度内只允许采用一次单独计税",
                 "若并入综合所得更有利（低收入者常见），须两种方式各算一遍取低"],
        params={"bonus": str(bonus)},
    )


def iit_business(annual_profit, cost_deduction=0, has_comprehensive=False):
    """经营所得（个体户/个人独资/合伙企业个人合伙人）：五级超额累进。

    annual_profit      年度收入总额 − 成本费用等（元）
    cost_deduction     另可扣除的成本（元）
    has_comprehensive  是否同时有综合所得：
                       False → 可减除 6 万/年（综合所得未扣时）；
                       True  → 不得重复减除生计费用。
    P0-C：≤200 万部分减半（现行优惠至 2027-12-31），在结果中标注口径。
    """
    profit = D(str(annual_profit))
    cost = D(str(cost_deduction))
    basic = D(0) if has_comprehensive else D(60000)
    taxable = profit - cost - basic
    if taxable <= 0:
        return CalcResult(
            "iit.business", D(0),
            formula=f"应纳税所得额 {taxable} ≤ 0，不纳税",
            steps=[{"label": "应纳税所得额", "expr": f"{profit} − {cost} − {basic}", "value": taxable}],
            basis=[BASIS_BIZ],
            caveats=["经营所得生计费用 6 万/年仅在无综合所得时可减除，避免重复扣除"],
            params={"annual_profit": str(profit), "cost_deduction": str(cost),
                    "has_comprehensive": has_comprehensive, "口径": "经营所得五级（减除6万）"},
        )
    rate, quick = _bracket(taxable, BRACKET_BIZ)
    gross = money(taxable * rate - quick)
    half = (not has_comprehensive and taxable <= D("2000000"))
    tax = money(gross / 2) if half else gross
    steps = [{"label": "应纳税所得额", "expr": f"{profit} − {cost} − {basic}", "value": taxable},
             {"label": f"适用 {rate * 100}%、速算扣除 {quick}",
              "expr": f"{taxable} × {rate} − {quick}", "value": gross}]
    if half:
        steps.append({"label": "≤200 万部分减半（至 2027-12-31）",
                      "expr": f"{gross} ÷ 2", "value": tax})
    return CalcResult(
        "iit.business", tax,
        formula=f"{taxable} × {rate * 100}% − {quick}" + (f" = {gross} ÷ 2 = {tax}（减半）" if half else f" = {tax}"),
        steps=steps,
        basis=[BASIS_BIZ],
        caveats=[("无综合所得：可减除 6 万/年；" if not has_comprehensive else
                  "同时有综合所得：6 万已在综合所得减除，此处不重复扣减；") +
                 ("≤200 万部分减半优惠已计入（至 2027-12-31）" if half else
                  "超过 200 万或存在综合所得，本次未计减半优惠，须人工核对适用条件"),
                 "经营所得按年计算、分月/季预缴、次年 3 月 31 日前汇算清缴"],
        params={"annual_profit": str(profit), "cost_deduction": str(cost),
                "has_comprehensive": has_comprehensive,
                "口径": "经营所得五级（6万减除+200万减半）"},
    )
