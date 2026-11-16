#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
router.py — 计算意图识别与语义参数抽取
=======================================

【红线】识别到计算类问题 → 只调本地确定性脚本，LLM 不产出数值。
       缺关键条件 → need_params（追问），绝不把缺失项默认成有利条件。

P0-A（2026-11-16）重写要点：
  - 金额解析支持中文复合数词（"10万零1元" → 100001）
  - 按金额邻近标签做语义槽位抽取（销项/进项、从业人数、套数面积、
    征收率、附加税基数、扣除项目名等），不再按出现顺序瞎映射
  - 每个 kind 定义必需槽位；缺失即 need_params，返回缺项清单
  - 采纳的默认值写入 assumptions；有假设时 confidence < 1.0
"""

import re
from decimal import Decimal

from . import CalcResult

D = Decimal

CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def _cn_to_int(s: str):
    """中文数词→整数（十/百/千/万）；阿拉伯数字原样返回；无法解析返回 None。"""
    if not s:
        return None
    s = s.replace(",", "")
    if s.isdigit():
        return int(s)
    total, cur, seen = 0, 0, False
    for ch in s:
        if ch in CN_DIGITS:
            cur = CN_DIGITS[ch]
            seen = True
        elif ch == "十" and not seen:
            total += 10; cur = 0; seen = True
        elif ch in ("十", "百", "千"):
            unit = {"十": 10, "百": 100, "千": 1000}[ch]
            total += (cur or 1) * unit
            cur = 0
            seen = True
        elif ch == "万":
            total = (total + cur) * 10000
            cur = 0
            seen = True
        else:
            return None
    return total + cur if seen else None


# 金额 token：数字（阿拉伯或中文）+ 单位 + 可选"零N"尾数 + 可选量词
AMT_TOKEN_RE = re.compile(
    r"(?P<minus>-)?"
    r"(?P<num>\d+(?:,\d{3})*(?:\.\d+)?|[零〇一二三四五六七八九十百千两]+)\s*"
    r"(?P<unit>亿|万|千)?\s*"
    r"(?P<tail>零\s*\d+|零\s*[一二三四五六七八九])?\s*"
    r"(?P<suffix>元|万元|亿元|平方米|㎡|平|人|次|个)?"
)
RATE_RE = re.compile(r"(\d+(?:\.\d+)?|[零〇一二三四五六七八九]+)\s*[%％]")


class Token:
    __slots__ = ("value", "start", "end", "raw", "suffix", "_ctx_text", "text")

    def __init__(self, value, start, end, raw, suffix):
        self.value = value
        self.start = start
        self.end = end
        self.raw = raw
        self.suffix = suffix

    def __repr__(self):
        return f"Token({self.value}, {self.raw!r})"


def _normalize_compound(text: str) -> str:
    """中文复合金额规范化：'十万元零一元' → '100001元'（先于 token 解析）。"""
    def repl(m):
        a, b = _cn_to_int(m.group(1)), _cn_to_int(m.group(3))
        if a is None or b is None:
            return m.group(0)
        mult = 10000 if m.group(2) == "万" else 100000000
        return f"{a * mult + b}元"
    return re.sub(
        r"([零〇一二三四五六七八九十百千\d]+)([万亿])元?零([零〇一二三四五六七八九十百千\d]+)元",
        repl, text or "")


def _parse_tokens(text: str):
    """解析金额/数量 token，保留位置用于语义标签匹配。"""
    text = _normalize_compound(text)
    tokens = []
    for m in AMT_TOKEN_RE.finditer(text or ""):
        num_s = m.group("num")
        unit = m.group("unit") or ""
        tail_s = (m.group("tail") or "").replace("零", "").replace(" ", "")
        suffix = m.group("suffix") or ""
        # 排除年份/文号语境（2018年、〔2024〕等）
        if not unit and not tail_s and num_s.isdigit() and 1900 <= int(num_s) <= 2100:
            ctx = text[max(0, m.start() - 2): min(len(text), m.end() + 2)]
            if re.search(r"[年号〕\]）)]|[〔\[（(]\s*20", ctx):
                continue
        # 纯中文数字（如"一般纳税人"的"一"、"二套房"的"二"）无单位/量词时不算金额
        if not unit and not tail_s and not suffix and not num_s.isdigit():
            continue
        # 无单位无尾数、且不是明确量词的小数字，多为税率/件数，跳过金额候选
        if not unit and not tail_s and not suffix and num_s.isdigit() and int(num_s) < 100:
            continue
        n = _cn_to_int(num_s)
        if n is None:
            continue
        value = D(n)
        if unit == "亿":
            value *= D(100000000)
        elif unit == "万":
            value *= D(10000)
        elif unit == "千":
            value *= D(1000)
        if tail_s:
            value += D(str(_cn_to_int(tail_s)))
        if m.group("minus"):
            value = -value
        tokens.append(Token(value, m.start(), m.end(), m.group(0).strip(), suffix))
    return tokens


def _parse_amounts(text):
    """兼容旧接口：返回金额数值列表。"""
    return [t.value for t in _parse_tokens(text)]


# 意图关键词 → (tax_kind, pattern)
INTENTS = [
    ("vat_small", r"(小规模|月销售额|季度销售额|起征点).{0,16}(增值税|税|缴|交|免)"),
    ("vat_general", r"(一般纳税人|销项|进项|留抵).{0,16}(增值税|税|缴|交|抵)"),
    ("vat_simple", r"(简易计税|征收率|差额征税).{0,16}(税|计算|缴)"),
    ("surcharge", r"(城建|城市维护建设|教育费附加|地方教育|附加税|两费)"),
    ("cit_deduction", r"(扣除比例|扣除限额|职工教育经费|广宣费|广告费|业务招待费|招待费|捐赠|福利费|工会经费)"),
    ("iit_bonus", r"(年终奖|全年一次性奖金|一次性奖金)"),
    ("iit_business", r"(经营所得|个体户|个体工商户|个人独资).{0,22}(个税|所得税|税)"),
    ("iit_comprehensive", r"(工资|月薪|年薪|个税|个人所得税|预扣|专项附加|累计收入).{0,22}(多少|缴|交|算|预扣|税)"),
    ("cit_quarterly", r"(企业所得税|季度预缴|汇算|小微|小型微利).{0,24}(多少|缴|交|算|预缴|税率)|(利润|所得).{0,32}企业所得税"),
    ("stamp", r"(印花税|应税凭证|税目)"),
    ("deed", r"(契税|首套|二套|购房|买房)"),
]

CALC_VERB_RE = re.compile(
    r"(多少|怎么算|怎么缴|怎么交|算一下|算下|计算|应缴|应纳|要交|要缴|缴多少|交多少|税额多少|多少钱|能扣|可扣|扣除限额)")
TAX_TERM_RE = re.compile(
    r"(增值税|个税|个人所得税|企业所得税|印花税|契税|城建|教育费附加|附加税|年终奖|社保|残保金|所得税)")


def _detect_intent(text):
    text = text or ""
    if re.search(r"听谁的|以哪个为准|哪个为准|到底听|能直接用来算税|口径冲突|冲突时听|法条写|附的税率表", text):
        return None
    tokens = _parse_tokens(text)
    if not tokens:
        return None
    if not (CALC_VERB_RE.search(text) or TAX_TERM_RE.search(text)):
        return None
    for kind, pat in INTENTS:
        if re.search(pat, text):
            return kind
    if "增值" in text or "发票" in text:
        return "vat_small"
    if "个税" in text or "工资" in text:
        return "iit_comprehensive"
    if "企业所得税" in text or "小微" in text:
        return "cit_quarterly"
    return None


def _ctx(text, tok, before=8, after=4):
    return text[max(0, tok.start - before): min(len(text), tok.end + after)]


def _find_token(tokens, patterns, exclude=()):
    """取标签距金额最近（且紧邻）的 token。"""
    best, best_d = None, 10 ** 6
    for tok in tokens:
        d = min((x for x in (_label_dist(tok, p) for p in patterns) if x is not None),
                default=None)
        if d is None:
            continue
        if any(_label_dist(tok, p) is not None for p in exclude):
            continue
        if d < best_d:
            best, best_d = tok, d
    return best


def _label_dist(tok, pattern, max_dist=3):
    """标签结束到金额起点 ≤max_dist 字才算命中，防止相邻金额标签串窗
    （'销项13万，进项8万' 不得把进项当销项）。"""
    best = None
    for m in re.finditer(pattern, tok.text or ""):
        d = tok.start - m.end()
        if 0 <= d <= max_dist and (best is None or d < best):
            best = d
    return best


def _need(kind, params, missing, message="缺少必要参数，无法给出确定税额"):
    return CalcResult.fail(kind, message, params, missing=missing)


def _attach_ctx(text, tokens):
    for tok in tokens:
        tok.text = text
        tok._ctx_text = _ctx(text, tok)


# deduction 项目别名（P0-C 会扩展公式，这里先保证项目名不被误默认）
DEDUCTION_ALIASES = [
    ("业务招待费", r"招待费|业务招待"),
    ("广告费和业务宣传费", r"广宣费|广告费|业务宣传费|宣传费"),
    ("职工教育经费", r"职工教育|教育经费"),
    ("职工福利费", r"福利费"),
    ("工会经费", r"工会经费"),
    ("公益性捐赠", r"捐赠"),
]


def _extract(text, kind, tokens):
    """语义槽位抽取 → (params, assumptions, missing)。无金额顺序假设。"""
    p, asm, miss = {}, [], []
    _attach_ctx(text, tokens)
    rates = [D(str(_cn_to_int(m.group(1)))) / 100 for m in RATE_RE.finditer(text)]

    def take(patterns, key, exclude=(), required=False, label=None):
        tok = _find_token(tokens, patterns, exclude)
        if tok is not None:
            p[key] = str(tok.value)
            return tok
        if required:
            miss.append(label or key)
        return None

    if kind == "vat_small":
        take((r"销售额|销售|月销|季度销售|不含税",), "sales", required=True, label="销售额")
        if "季度" in text:
            p["period"] = "quarter"
        else:
            p["period"] = "month"
            if "月" not in text:
                asm.append(" Period=month（按月销售额判断起征点）".strip())
        # 5% 征收率 / 销售不动产 → 5%；3% 显式 → 3%
        if re.search(r"5\s*[%％]|征收率\s*五|不动产", text):
            p["levy_rate"] = "5"
            p["deemed"] = False
        else:
            p["levy_rate"] = "3"
            p["deemed"] = True
            if not re.search(r"3\s*[%％]", text):
                asm.append("征收率=3%（小规模货物/服务默认，3% 减按 1% 至 2027-12-31）")

    elif kind == "vat_general":
        sales_tax = take((r"销项",), "sales_tax", exclude=(r"进项",))
        inp = take((r"进项",), "input_tax", exclude=(r"销项",),
                   required=True, label="进项税额")
        if inp is None and sales_tax is not None and not re.search(r"无进项|没有进项", text):
            miss.append("进项税额（未提供销项与进项，无法算应纳税额）")
        take((r"销售额|销售|不含税",), "sales", exclude=(r"销项", r"进项"))
        p["rate"] = "13"
        if re.search(r"9\s*[%％]", text):
            p["rate"] = "9"
        elif re.search(r"6\s*[%％]", text):
            p["rate"] = "6"
        elif not rates:
            asm.append("税率=13%（销售货物一般税率，服务/不动产可能适用 9%/6%）")

    elif kind == "vat_simple":
        take((r"销售额|销售|不含税",), "sales", required=True, label="销售额")
        p["rate"] = "5" if re.search(r"5\s*[%％]|不动产", text) else "3"
        take((r"扣除|差额",), "deduction")

    elif kind == "surcharge":
        # 附加税基数只认"增值税/实缴增值税"邻近金额，绝不取 sales
        take((r"增值税|实缴|已缴|已纳",), "vat_paid", required=True, label="实缴增值税额")
        if re.search(r"县城|城镇|县", text):
            p["city_rate"] = "5"; p["region"] = "县城镇"
        elif re.search(r"其他|乡镇|乡村", text):
            p["city_rate"] = "1"; p["region"] = "其他"
        else:
            p["city_rate"] = "7"; p["region"] = "市区"
            if "市区" not in text:
                asm.append("城建税率=7%（按市区；县城镇 5%、其他 1%）")

    elif kind == "iit_comprehensive":
        salary = take((r"年薪|全年|年度|累计|收入|工资|月薪",), "salary", required=True, label="工资收入")
        if re.search(r"年薪|全年|年度|全年一次性|一年", text):
            p["period"] = "annual"
            p["months_paid"] = 12
        elif re.search(r"月薪|每月|月工资", text):
            p["period"] = "month"
            p["months_paid"] = 1
        elif re.search(r"\d+\s*个月|累计\s*\d+\s*月", text):
            p["period"] = "annual"
            p["months_paid"] = 12
            asm.append("累计 12 个月按年度综合所得口径")
        else:
            miss.append("收入期间（月薪 / 年薪 / 累计月数——不同口径税额不同）")
        take((r"三险一金|社保|个人负担",), "social_insurance")
        take((r"专项附加|专项扣除|附加扣除",), "special_deduction")
        p["threshold"] = "5000"
        asm.append("基本减除费用=5000 元/月；三险一金与专项附加扣除未提供时按 0")

    elif kind == "iit_bonus":
        take((r"年终奖|奖金|一次性奖金",), "bonus", required=True, label="奖金金额")

    elif kind == "iit_business":
        take((r"利润|所得|收入|净额",), "annual_profit", required=True, label="年度经营所得")
        if re.search(r"综合所得|工资", text):
            p["has_comprehensive"] = True
        else:
            p["has_comprehensive"] = False
            asm.append("假设无综合所得：可减除 6 万元/年，≤200 万部分减半（P0-C 实现）")
        take((r"成本|费用扣除",), "cost_deduction")

    elif kind == "cit_quarterly":
        take((r"利润|所得|应纳税所得",), "profit", required=True, label="年度利润/所得额")
        emp = take((r"从业人数|员工|人数|人员",), "employees", required=True, label="从业人数")
        ast = take((r"资产|资产总额",), "assets", required=True, label="资产总额")
        if emp is not None and ast is not None:
            sm = D(emp.value) <= 300 and D(ast.value) <= D("50000000")
            p["is_small"] = sm
            if sm:
                asm.append("按提供的人数与资产判定为小微，仍需确认行业非限制/禁止类")
        if "is_small" not in p:
            miss.append("是否属于小型微利企业（需结合人数与资产判定）")

    elif kind == "cit_deduction":
        name = next((n for n, pat in DEDUCTION_ALIASES if re.search(pat, text)), None)
        if name is None:
            miss.append("扣除项目名（职工教育经费 / 业务招待费 / 广宣费等）")
        else:
            p["name"] = name
        take((r"销售收入|营业收入|收入|销售额|利润总额|利润|工资薪金|工资总额",), "base_amount", required=True, label="计算基数（收入/工资薪金/利润总额）")
        take((r"实际发生|发生额|发生",), "incurred_amount")
        m_ind = re.search(r"化妆品制造|化妆品销售|医药制造|药品制造|饮料制造(?!酒)", text)
        if m_ind:
            p["industry"] = m_ind.group(0)
        if name == "职工福利费" and "base_amount" in p:
            p["base_label"] = "工资薪金总额"
        if name in ("职工教育经费", "工会经费", "职工福利费") and "base_amount" in p:
            asm.append("该类扣除基数应为工资薪金总额；若问题给的是销售收入，请补充工资薪金总额")

    elif kind == "stamp":
        from .stamp import STAMP_ITEMS
        found = [n for n in STAMP_ITEMS if n in text]
        if not found:
            miss.append("印花税税目（如买卖合同、租赁合同、借款合同）")
        else:
            p["items"] = [[n, str(tokens[0].value)] for n in found] if tokens else []
        take((r"金额|价款|合同",), "amount")
        if re.search(r"未分别列明|没有分别列明|未分开列|未分项", text):
            p["listed_separately"] = False

    elif kind == "deed":
        take((r"成交价|房价|价格|总价|房|购房",), "price", required=True, label="成交价格")
        if re.search(r"二套|第二套|二套房", text):
            p["is_first_home"] = False
        elif re.search(r"首套|唯一住房|第一套", text):
            p["is_first_home"] = True
        else:
            miss.append("住房套数（首套 / 二套）")
        area_tok = next((t for t in tokens
                         if _label_dist(t, r"面积") is not None
                         or t.suffix in ("平方米", "㎡", "平")), None)
        if area_tok is not None:
            p["area"] = str(area_tok.value)
        else:
            miss.append("建筑面积（是否 ≤140㎡ 决定税率）")
        p["region"] = "全国"
        asm.append("地区口径=全国；省级具体税率与减免须核对属地公告")

    return p, asm, miss


def route(question: str, params: dict | None = None):
    """路由入口：显式 params 优先；自然语言按语义槽位抽取，缺参即追问。"""
    params = dict(params or {})
    kind = params.pop("kind", None) or _detect_intent(question or "")
    if kind is None:
        return None

    from . import vat, iit, cit, stamp

    explicit = bool(params)
    assumptions = []
    if not explicit:
        tokens = _parse_tokens(question or "")
        params, assumptions, missing = _extract(question or "", kind, tokens)
        if missing:
            return _need(kind, params, missing)
    else:
        missing = []

    try:
        if kind == "vat_small":
            r = vat.vat_small_scale(params.get("sales", 0),
                                    period=params.get("period", "month"),
                                    levy_rate=params.get("levy_rate", "3"),
                                    deemed=params.get("deemed", True))
        elif kind == "vat_general":
            if "sales_tax" in params and "input_tax" in params:
                r = vat.vat_general(params.get("sales", 0), params["input_tax"],
                                    rate=params.get("rate", "13"), sales_tax=params["sales_tax"])
            else:
                r = vat.vat_general(params.get("sales", 0), params.get("input_tax", 0),
                                    rate=params.get("rate", "13"))
        elif kind == "vat_simple":
            r = vat.vat_simple(params.get("sales", 0), rate=params.get("rate", "3"),
                               deduction=params.get("deduction", 0))
        elif kind == "surcharge":
            r = vat.surcharge(params.get("vat_paid", 0),
                              city_rate=params.get("city_rate", "7"),
                              region=params.get("region", "市区"))
        elif kind == "iit_comprehensive":
            r = iit.iit_comprehensive(
                params.get("salary", 0), months_paid=int(params.get("months_paid", 1)),
                social_insurance=params.get("social_insurance", 0),
                special_deduction=params.get("special_deduction", 0))
        elif kind == "iit_bonus":
            r = iit.iit_annual_bonus(params.get("bonus", 0))
        elif kind == "iit_business":
            r = iit.iit_business(
                params.get("annual_profit", 0),
                cost_deduction=params.get("cost_deduction", 0),
                has_comprehensive=bool(params.get("has_comprehensive", False)))
        elif kind == "cit_quarterly":
            r = cit.cit_quarterly(params.get("profit", 0),
                                  is_small=params.get("is_small", True),
                                  employees=int(params.get("employees", 0)),
                                  assets=params.get("assets", 0))
        elif kind == "cit_deduction":
            args = dict(params)
            args.pop("base_label", None)
            r = cit.cit_deduction(args.get("name"), args.get("base_amount", 0),
                                  args.get("incurred_amount"), industry=args.get("industry"))
        elif kind == "stamp":
            items = params.get("items") or []
            if not items:
                from .stamp import STAMP_ITEMS
                items = [(n, params.get("amount", params.get("sales", 0)))
                         for n in STAMP_ITEMS if n in (question or "")]
            r = stamp.stamp_duty([(k, v) for k, v in items],
                                 listed_separately=params.get("listed_separately", True))
        elif kind == "deed":
            r = stamp.deed_tax(params.get("price", 0),
                               is_first_home=params.get("is_first_home", True),
                               area=float(params.get("area", 140)),
                               region=params.get("region", "全国"))
        else:
            return CalcResult.fail(kind, f"未实现的计算类型 {kind}")
    except Exception as exc:  # noqa: BLE001
        return CalcResult.fail(kind, f"计算失败：{exc}", params, missing=missing)

    if isinstance(r, dict) and r.get("ok"):
        # P0-A：本次输入/假设/置信度随结果返回；有假设不得为 1.0
        r["assumptions"] = list(dict.fromkeys((r.get("assumptions") or []) + assumptions))
        r["confidence"] = 1.0 if not r["assumptions"] else 0.9
        r["params"] = {**r.get("params", {}), **{k: v for k, v in params.items()
                                                 if k not in r.get("params", {})}}
    return r
