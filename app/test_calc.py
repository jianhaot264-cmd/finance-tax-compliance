#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G1：计算模块 35 例确定性回归（零第三方依赖）。
运行：python test_calc.py   退出码 0=全绿。"""
from decimal import Decimal
from tax_calc import vat, iit, cit, stamp

D = Decimal
CASES = []

def case(name, fn, expect):
    CASES.append((name, fn, D(str(expect))))

# 增值税小规模（起征点边界）
case("小规模 99999 免征", lambda: vat.vat_small_scale(99999), 0)
case("小规模 100000 免征", lambda: vat.vat_small_scale(100000), 0)
case("小规模 100001 征1%", lambda: vat.vat_small_scale(100001), 1000.01)
case("小规模 300000 季度免征", lambda: vat.vat_small_scale(300000, period="quarter"), 0)
case("小规模 300001 季度1%", lambda: vat.vat_small_scale(300001, period="quarter"), 3000.01)
case("小规模 5%征收率 100万", lambda: vat.vat_small_scale(1000000, levy_rate="5", deemed=False), 50000)
# 一般计税
case("一般计税13%销13进8", lambda: vat.vat_general(1000000, 80000, "13"), 50000)
case("一般计税9%", lambda: vat.vat_general(1000000, 0, "9"), 90000)
case("一般计税留抵", lambda: vat.vat_general(1000000, 200000, "13"), 0)
# 简易/附加
case("简易3%", lambda: vat.vat_simple(100000, "3"), 3000)
case("简易5%不动产", lambda: vat.vat_simple(1000000, "5"), 50000)
case("附加税市区", lambda: vat.surcharge(5000, "7", "市区"), 600)
case("附加税县镇", lambda: vat.surcharge(5000, "5", "县城镇"), 500)
# 个税综合
case("月薪2万首月预扣", lambda: iit.iit_comprehensive(20000, 1), 450)  # 年度税率表 3%
case("12个月累计24万", lambda: iit.iit_comprehensive(240000, 12), 19080)
case("累计≤0不预缴", lambda: iit.iit_comprehensive(3000, 1), 0)
case("有专项附加", lambda: iit.iit_comprehensive(240000, 12, 12000, 24000), 11880)
# 年终奖
case("年终奖36000", lambda: iit.iit_annual_bonus(36000), 1080)
case("年终奖144000", lambda: iit.iit_annual_bonus(144000), 14190)
case("年终奖临界144000.01", lambda: iit.iit_annual_bonus(144000.01), 27390)
# 经营所得（P0-C 目标：20万→8750）
case("经营20万无综合所得", lambda: iit.iit_business(200000), 8750)
case("经营0", lambda: iit.iit_business(0), 0)
# 企业所得税
case("小微300万", lambda: cit.cit_quarterly(3000000, True, 100, 10000000), 150000)
case("人数超标25%", lambda: cit.cit_quarterly(1000000, True, 400, 10000000), 250000)
case("资产超标25%", lambda: cit.cit_quarterly(1000000, True, 100, 60000000), 250000)
case("亏损不预缴", lambda: cit.cit_quarterly(-100000), 0)
# 扣除（P0-C 目标）
case("招待费3万/1000万双限", lambda: cit.cit_deduction("业务招待费", 10000000, 30000), 18000)
case("招待费10万/1000万双限", lambda: cit.cit_deduction("业务招待费", 10000000, 100000), 50000)
case("广宣费一般15%", lambda: cit.cit_deduction("广告费和业务宣传费", 10000000), 1500000)
case("广宣费特定30%", lambda: cit.cit_deduction("广告费和业务宣传费", 10000000, industry="special"), 3000000)
case("工会经费2%", lambda: cit.cit_deduction("工会经费", 1000000), 20000)
# 印花/契税
case("印花买卖合同", lambda: stamp.stamp_duty([("买卖合同", 1000000)]), 300)
case("印花未列明从高", lambda: stamp.stamp_duty([("买卖合同", 1000000), ("借款合同", 1000000)], False), 2000)
case("契税首套140", lambda: stamp.deed_tax(1000000, True, 140), 10000)
case("契税二套150", lambda: stamp.deed_tax(1000000, False, 150), 20000)

def main():
    ok = 0
    for name, fn, expect in CASES:
        try:
            r = fn()
            got = D(str(r.get("value"))) if r and r.get("ok") else None
            passed = got == expect
        except Exception as exc:
            got, passed = f"EXC {exc}", False
        if passed:
            ok += 1
        else:
            print(f"FAIL {name}: expect={expect} got={got}")
    print(f"G1 计算模块: {ok}/{len(CASES)} passed")
    return 0 if ok == len(CASES) else 1

if __name__ == "__main__":
    exit(main())
