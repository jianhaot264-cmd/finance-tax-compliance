#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""answer_engine.py — 检索答案合成引擎（自 server.py 抽出）

意图判定（时间/时点/金额/办理/渠道/免征/判定/对比）→ 相关性过滤 → 按意图抽句。
只做条目原文切片与拼接，不改写、不生成新事实；抽不到即回退缺口。
不依赖 server 全局：entry_map 由调用方传入。
"""
import re


try:
    from semantic import expand as _sem_expand
except Exception:  # 语义图缺失时降级，不影响主流程
    def _sem_expand(_q, limit=6):
        return []


def _q_terms(q):
    """问题关键词：中文 2-gram + 3 位以上数字（文号/年份/比例）。"""
    text = re.sub(r"[？?！!。，,、；;：:\s]", "", q or "")
    grams = {text[i:i + 2] for i in range(len(text) - 1)}
    nums = set(re.findall(r"\d{3,}", q or ""))
    return {g for g in grams if re.search(r"[\u4e00-\u9fff]", g)} | nums


def _entry_text(e):
    f = e.get("fields") or {}
    parts = [e.get("title", ""), str(f.get("核心条款", "")), str(f.get("合规要点", "")),
             str(f.get("常见问法", "")), str(f.get("适用范围", "")),
             str(f.get("定义", "")), str(e.get("body_md", ""))[:400]]
    return " ".join(parts)


def _entry_relevance(q, e):
    terms = _q_terms(q)
    if not terms:
        return 0.0
    text = _entry_text(e)
    return sum(1 for t in terms if t in text) / len(terms)


def _has_content(e):
    f = e.get("fields") or {}
    return bool(str(f.get("核心条款", "")).strip() or str(f.get("合规要点", "")).strip()
                or str(f.get("定义", "")).strip() or len(str(e.get("body_md", ""))) > 40)


def _filtered_hits(q, v5_hits, entry_map, min_rel=0.12, topk=6):
    """G4：只保留有内容且与问题有关键词重合的条目。
    过滤是收紧（不会让原本弃答的问题作答），不影响任何置信阈值。"""
    out = []
    for h in v5_hits:
        e = entry_map.get(h["id"])
        if not e or not _has_content(e):
            continue
        if _entry_relevance(q, e) < min_rel:
            continue
        out.append(e)
        if len(out) >= topk:
            break
    return out


def _clean(text):
    return re.sub(r"[*`#|]", "", str(text or "")).replace("\n", " ").strip()


def _sentences(e):
    f = e.get("fields") or {}
    raw = " ".join(str(f.get(k, "")) for k in
                   ("核心条款", "合规要点", "定义", "公布/施行", "时效性"))
    raw += " " + str(e.get("body_md", ""))
    out = []
    for s in re.split(r"[。；\n]|(?=\s?[①②③④⑤⑥⑦⑧⑨⑩])|\s{2,}", _clean(raw)):
        s = s.strip(" ：:，,、")
        if 8 <= len(s) <= 220:
            out.append(s)
    return out


# 问题意图 → 抽句关键词（句子必须命中至少一个，否则视为该条目未直接回答）
SHAPE_RULES = [
    ("timepoint", r"什么时候(确认|申报|缴纳|预缴|扣缴)|何时(确认|申报|缴纳)|纳税义务发生", ["确认", "之日", "当日", "次月", "收款日", "纳税义务发生", "申报"]),
    ("time",   r"什么时候|何时|施行|生效|执行期|到期|截止", ["施行", "生效", "自", "年", "月", "日"]),
    ("amount", r"多少|比例|限额|税率|额度|几%|多少钱", ["%", "‰", "限额", "比例", "不超过", "以下", "减按", "免征", "起征点"]),
    ("howto",  r"怎么办|怎么处理|如何办理|怎么操作|流程|材料|怎么开|怎么红冲", ["应当", "须", "需要", "办理", "提交", "申请", "开具", "红冲", "作废", "重开"]),
    ("where",  r"怎么查|哪里查|在哪查|查询|网站|入口|渠道", ["网站", "平台", "电子税务局", "12366", "税务总局", "查询", "办税"]),
    ("exempt", r"免征|免税|还能免|能不能免|不征税|起征点", ["免征", "免税", "起征点", "减按", "不征"]),
    ("judge",  r"能不能|可以吗|是否|有效吗|允许吗|能否", ["不得", "应当", "可以", "无效", "有效", "免征", "准予"]),
    ("diff",   r"区别|差异|不同|有什么不一样", []),
]


def _answer_shape(q):
    for name, pat, kws in SHAPE_RULES:
        if re.search(pat, q or ""):
            return name, kws
    return "general", []


def _synth_conclusion(q, entries):
    """G4 v2：按问题意图在多个条目中抽取原文句合成结论。
    只做原文切片与拼接（含来源条目编号），不改写、不生成新事实；
    抽不到对应类型句子时如实说明缺口，不退化成虚假结论。"""
    if not entries:
        return None
    shape, kws = _answer_shape(q)
    qterms = _q_terms(q)
    best = None  # (score, sentence, entry)
    cands = []   # 全部候选：(score, 序号, 句子, 条目)，用于「主规则优先」二次选择
    for _rank, e in enumerate(entries[:8]):
        for s in _sentences(e):
            hit_q = sum(1 for t in qterms if t in s)
            # 句子或条目标题必须包含问题实体（2-gram）：
            # 允许"2026-01-01 施行"这类无主语短句通过条目标题对齐。
            ent_in_title = any(t in str(e.get("title", "")) for t in qterms)
            allow_title_ent = shape in ("time", "amount")
            if hit_q == 0 and not (allow_title_ent and ent_in_title):
                continue
            if shape == "time":
                # 按用户用词对齐：问"施行"只接受含"施行"的句子，问"生效"才接受"生效"
                need = "施行" if "施行" in q else ("生效" if "生效" in q else None)
                if need and need not in s:
                    continue
                if not re.search(r"施行|生效|自.*起", s):
                    continue
                # 必须有完整日期（YYYY-… 或 X月X日），避免"2026 年起自选生效"类口径句
                if not re.search(r"\d{4}\s*[-年]\s*\d{1,2}|\d{1,2}\s*月\s*\d{1,2}\s*日", s):
                    continue
            if shape == "timepoint" and not re.search(r"确认|之日|当日|次月|收款日|发生", s):
                continue
            if shape == "exempt" and not re.search(r"免征|免税|起征点", s):
                continue
            if shape == "howto":
                # 问"丢失/重开/红冲"等具体场景时，句子须命中同一场景词，否则回退缺口
                scene = re.search(r"丢失|遗失|重开|红冲|作废|退回", q or "")
                if scene and scene.group(0) not in s:
                    continue
                if not re.search(r"应当|须|需要|办理|提交|申请|开具|红冲|作废|重开|丢失|遗失", s):
                    continue
            hit_kw = sum(1 for k in kws if k in s) if kws else 0
            score = hit_kw * 3 + hit_q + (1 if ent_in_title else 0)
            if shape == "time" and "施行" in s:
                score += 3
            # 场景对齐加权：问赊销/分期时，"分期收款/收款日"句优先
            if re.search(r"赊销|分期", q or "") and re.search(r"分期收款|收款日", s):
                score += 3
            # 检索排名与标题命中同时参与打分：避免靠后条目的长句凭关键词数量压过第一名
            # 另：同一句若出自「核心条款」（事实条款）优先于「合规要点」（建议性提示）
            # 注意：核心条款常含 **加粗** 等 Markdown 标记，而句子经 _clean 已去标记。
            # 必须先 _clean 再比对，否则「核心条款句」判定恒为 False（HTS 题曾因此误选争议救济句）。
            _core_txt = _clean(str((e.get("fields") or {}).get("核心条款", ""))).replace(" ", "")
            _is_core = bool(_core_txt) and (s.replace(" ", "") in _core_txt)
            # 排名主导：结论句优先取自检索首位条目，避免靠后条目凭关键词数量跨条目抢句
            score = (hit_kw * 3 + hit_q
                     + (4 if ent_in_title else 0)
                     + (8 if _rank == 0 else (4 if _rank == 1 else 0))
                     - _rank * 0.4
                     + (3 if _is_core else 0))
            # 事实型「什么/哪些」问题：含判例、文号、法条号等可核验标识的句子优先，
            # 避免把「建议/风险提示」类句子当成事实结论
            if shape == "general" and re.search(r"什么|哪些|哪几", q or ""):
                if re.search(r"[A-Za-z][A-Za-z.&'\- ]{3,}|第[一二三四五六七八九十百零\d]+条"
                             r"|\d{4}\s*年?\s*第?\s*\d+\s*号|§", s):
                    score += 2
            # 义务型提问（「需要报吗/要不要申报/是否必须登记」）：优先含义务表述的句子，
            # 避免答成「原则/口径」而漏掉「仍然必须申报」这一关键结论
            if re.search(r"(需要|要不要|是否|必须|用不用).{0,8}(报|申报|登记|备案|缴纳|缴)"
                         r"|要报吗|该报吗|要不要报|用不用报|不报会", q or ""):
                score += 3 if re.search(r"须|应当|应当|义务|必须|不免|不得免除|即使", s) else -3
            # 问税率/比例/费率：句子须含百分数，否则降权（避免答成门槛金额、税基口径等）
            if shape == "amount" and re.search(r"税率|比例|费率|百分比", q or ""):
                score += 4 if re.search(r"\d+(?:\.\d+)?\s*[%％]", s) else -4
            cands.append((score, len(cands), s, e))
            if best is None or score > best[0]:
                best = (score, s, e)
    # 主规则优先（2026-11-22）：同一条目内，若更靠前的句子与最高分相差 ≤2.5，
    # 视为「主条款」优先。条款列表的顺序本身承载语义（① 是主规则，⑤ 多是细节/期限），
    # 避免细节句因多命中一个意图词而顶掉主规则（9810 题曾因此答成「核算期」）。
    if cands and best:
        _top = max(c[0] for c in cands)
        _be = best[2]
        _pool = [c for c in cands if c[3].get("id") == _be.get("id") and c[0] >= _top - 2.5]
        if _pool:
            _pick = min(_pool, key=lambda c: c[1])
            best = (_pick[0], _pick[2], _pick[3])

    if shape == "diff" and len(entries) >= 2:
        parts = []
        for e in entries[:2]:
            cand = max(((_sum_q(s, qterms), s) for s in _sentences(e)), default=(0, ""))
            if cand[1]:
                parts.append(f"《{e['title']}》：{cand[1]}（依据 {e['id']}）")
        if parts:
            return "对比两条相关条目（均为原文摘录，未做取舍判断）：" + "；".join(parts)
    if best and best[0] >= (3 if shape == "general" else 4):
        s, e = best[1], best[2]
        return f"{s}（依据：{e['id']}《{e['title']}》）"
    # 未抽到匹配类型的句子：给最相关条目首句 + 明确缺口
    e = entries[0]
    first = next((s for s in _sentences(e)), "")
    if not first:
        return None
    # 语义兜底（2026-11-22）：没有命中问题意图的句子时，按语料共现语义图
    # 选「与问题语义最相关」的句子，而不是机械取第一句
    _ex = _sem_expand(q)
    if _ex:
        _scored = [(sum(1 for w in _ex if w in s), len(s), s) for s in _sentences(e)]
        _scored = [x for x in _scored if x[0] > 0]
        if _scored:
            _scored.sort(key=lambda x: (-x[0], x[1]))
            first = _scored[0][2]
    shape_cn = {"time": "时间/施行", "amount": "金额或比例", "howto": "办理步骤",
                "where": "查询渠道", "judge": "判定结论", "general": "直接答案"}.get(shape, "直接答案")
    return (f"知识库条目未直接给出「{shape_cn}」的原文表述；以下为最相关条目摘录："
            f"{first}（依据：{e['id']}《{e['title']}》）")


def _sum_q(s, qterms):
    return sum(1 for t in qterms if t in s)


def _excerpt_conclusion(q, entries):
    """兼容旧调用：统一走意图合成。"""
    return _synth_conclusion(q, entries)
