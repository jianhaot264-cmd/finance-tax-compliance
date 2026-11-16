# 财税合规问答系统 · Finance-Tax-Compliance

> **中国中小企业财税合规问答与自查工具（内部试点版）** —— 确定性涉税计算 · 可溯源 RAG · 三流一致核对（API 实验能力）· 合规清单生成（API 实验能力）
>
> **本工具仅用于辅助合规自查，不构成专业税务/法律意见。** 计算与拒答的当前门槛证据见 `reports/final-<date>.md`，指标定义见 `docs/METRICS.md`。

[![CI](https://github.com/jianhaot264-cmd/finance-tax-compliance/actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/Python-3.12-blue)
![Zero Deps](https://img.shields.io/badge/dependencies-0%20(纯标准库)-green)

**30 秒看懂**：① 问财税问题 → 引用法条出处回答（不编造）② 涉税计算 → 本地确定性引擎出算式（LLM 不算税）③ 三流一致核对与清单生成为 **API 实验能力**（前端暂无入口，正式使用前须自行构造请求并复核）④ 查业务事项 → 按收入/资产/费用/税费/往来/期末结转看适用范围、确认计量、会计分录、税务处理、税会差异与依据边界。所有回答附免责声明；法规条号与快照时间在结果中展示，但**引用是否支持结论尚未完成人工标注验证**。

---

## 一、核心能力（三大护城河）

### 1. 确定性计算 vs 生成式回答严格分离（P0 红线）

| 税种 | 覆盖 | 产出 |
|---|---|---|
| **增值税 + 附加税** | 一般计税（销项−进项）/ 简易计税 / 差额 / 留抵 / 小微免征 + 城建 7/5/1% + 教育费附加 3% + 地方教育 2% | 算式 + 分步 + 法条 |
| **个人所得税** | 综合所得累计预扣 / 年终奖单独计税 / 经营所得五级 | 算式 + 速算扣除数 |
| **企业所得税** | 小型微利 5% / 基本 25% / 扣除比例速查（6 项限额） | 算式 + 三条件判定 |
| **印花税 + 契税** | 13 税目（含分别列明/从高）+ 契税 2024 住房分档 | 算式 + 税目依据 |

- 计算类问题**强制路由本地引擎**，LLM 只做解释，**禁止产出数值结果**
- 每个结果含：代入数值的算式、分步明细、法条编号、适用日期、地区口径、政策快照时间
- 税率表内置在 `app/tax_calc/` 且带法条依据，改动须同步 `SNAPSHOT`

### 2. 答案可溯源（RAG + 可信度引擎）

- **检索必回出处原文片段**，无源时明确回答「未检索到权威依据」，严禁编造
- **可信度四层防线** `app/trust.py`：
  - L1 时效：到期/废止**硬闸** + 核验 30→180 天衰减
  - L2 权威：效力层级（法律→解释层）+ 新旧冲突提示
  - L3 幻觉：生成文本**逐数字/文号/条号溯源**，未溯源项触发 block
  - L4 聚合：信任分 + allow/warn/block 三级
- **每个回答自动挂载溯源四要素**：法条编号 · 适用日期 · 地区口径 · 政策快照时间

### 3. 合规免责（产品内三处必备）

首页 / 结果页 / README 均含：**「本工具仅用于辅助合规自查，不构成专业税务/法律意见」**

---

## 二、产品化功能（P1）

### 三流一致自动核对

输入发票 / 银行流水 / 合同的结构化文件（CSV / XLSX / JSON，一期），自动核对：

- **C1** 价税合计 = 不含税金额 + 税额（容差 ±0.10 元）
- **C2** 税额 = 不含税金额 × 税率
- **C3** 合同—发票—资金勾稽（发票 ≤ 合同、资金 ≤ 发票）
- **C4** 增值税税负率行业参考区间预警

产出 **可视化 HTML 核对报告**（问题分级：错误 / 预警 / 提示）。

### 合规检查清单生成

按企业类型（一般纳税人 / 小规模 / 个体户 / 小微企业）+ 税种生成：**申报时间线 + 资料清单 + 高中风险点**。

---

## 三、一键部署

```bash
# Docker（推荐）
docker-compose up -d        # → http://localhost:8777

# 或本地零依赖运行
cd app && python server.py 8777
```

**技术栈**：Python 3.12 **纯标准库**（运行时零第三方依赖）+ 原生前端（零框架）。离线可部署，无供应链风险。注：`e2e-test.py` / `test_business_deep.py` 两个 E2E 测试脚本需 Playwright，运行时不依赖。

**L0 逐字原文层**：`knowledge-base/corpus/` 存放逐字条文与 `manifest.json`（含双源链接、时效、SHA256），由 `app/import_corpus.py` 校验后生成 `app/corpus-articles.json`；新增/更新条文用 `app/fetch_corpus.py` 从两个官方源抓取并**逐条比对**（条数、条号连续性、NFKC 归一化后一致性任一不通过即拒绝入库），再由 `app/build_v5.py` 写入 `article_text`（当前 645 条）。L0 **不进 `build_kb.py` 的 FILES、不参与主检索索引**，只作溯源与引用；重建链须在 `build_v5.py` 前跑 `import_corpus.py`。

**可选能力 · 自适应外部核验（默认关闭）**：把 `app/config.json` 的 `external_lookup.enabled` 设为 `true` 后，Agent 会在时效 / 覆盖 / 冲突信号成立，且问题非精编规则、非计算、非澄清、非高风险、非超范围时，按 `SOURCES-CHANNELS.md` 白名单官方渠道核验四类硬事实，并把 `[外部核验·双源]` 证据作为更新 / 补充 / 冲突提示注入上下文；检索失败立即回落知识库。**离线部署保持默认关闭即可，行为与未开启时完全一致**。策略、可替换提示词条款与回归门禁见 `reports/adaptive-retrieval-reply-policy-2026-11-09.md`。

**本机启用方式**：在 `app/` 下新建 `config.local.json`（已加入 `.gitignore`，不入库）写入 `{"external_lookup":{"enabled":true}}` 后重启服务；仓库 `config.json` 保持 `false`，因此克隆/离线部署默认仍关闭，本机实例可单独开启。

---

## 四、API 速览

| 端点 | 方法 | 说明 |
|---|---|---|
| `/api/ask` | POST | 问答（计算类自动路由确定性引擎） |
| `/api/trust-check` | POST | LLM 生成文本事后溯源 |
| `/api/reconcile` | POST | 三流一致核对 |
| `/api/checklist` | POST | 合规检查清单生成 |
| `/api/business-cases` | GET | 业务事项结构化条目独立检索（?q=...；q 为空时列出全部 30 条并带 11 字段，供前端「业务事项」视图使用） |
| `/api/health` | GET | 健康检查 |
| `/api/kb` | GET | 知识库全量（472 条） |

```bash
curl -X POST http://localhost:8777/api/ask \
  -H "Content-Type: application/json" \
  -d '{"q":"小规模纳税人月销 50 万要交多少增值税？"}'
```

---

## 五、知识库

<!-- STATS:START · 由 app/gen_metrics.py 从 kb.json 自动生成，请勿手改 -->
**472 条**结构化条目 / **56 个主题文件** / **109 条**精编问答规则 / 30 张概念卡 / 30 条业务事项 / 645 条逐字法条，覆盖 18 税种 + 征管稽查 + 发票 + 社保非税 + 跨境 + 广东/大湾区 + 计税方法 + 复议诉讼 + 税收协定 + 会计准则 + 行业专项 + 立法跟踪 + 到期预警。
<!-- STATS:END -->

- **三层质量分级**：A 层 318（双官方信源，可直接引用）/ B1 4 / B2 150（回查原文）
- **权威性与更新**：效力层级标注 + 到期雷达（月度）+ 官方信源指纹巡检 + 五步重建链

---

## 六、开发与测试

```bash
# 单元/回归测试
cd app
python test_trust.py       # 可信度引擎 24 项
python e2e-test.py --smoke # UI 冒烟 19 项
python e2e-test.py         # 全量 e2e 83 项

# 知识库重建（改动 knowledge-base/ 后；import_corpus.py 必须在 build_v5.py 之前）
python build_kb.py && python enrich_kb.py && python build_concepts.py \
  && python import_corpus.py && python build_v5.py && python audit_kb.py \
  && python build_coverage_matrix.py

# 运行与巡检
..\start-qa.bat                  # 一键启动 v2：真实健康检查 + 轮询就绪 + 失败提示 + 日志落盘
schtasks /run /tn "TaxQA-Server" # 已注册的计划任务：pythonw 无控制台，不随会话退出
python test_system_audit.py      # 系统级审计（30 项：端点/问答模式/上下文/数据一致性/静态资源）
python test_business_deep.py     # 业务事项前端专项（9 项：深度块渲染 + 法源精确跳转）
python expiry_scan.py            # 到期雷达：90/60/30 天临期预警 -> reports/expiry-radar.md
```

CI（GitHub Actions）自动跑：语法检查 → trust 回归 → 计算引擎确定性断言 → 三流核对规则 → 免责声明存在性。

---

## 七、仓库规范

- **Topics**：`china-tax` · `tax-compliance` · `财税` · `llm-agent` · `self-hosted` · `rag` · `docker`
- **License**：[MIT](LICENSE)
- **架构图 / 缺口表 / 交接单**：见 `reports/` 与 `context-handoff-v13-2026-11-10.md`（当前基线；v9–v12 为历史快照）

---

## 免责声明

**本工具仅用于辅助合规自查，不构成专业税务/法律意见。** 所有结论以官方发布原文为准；知识库标注「待核验 / 草案 / 已到期」的字段在复核前不得作为现行依据。稽查案件、重大交易税务安排、争议应对等高风险事项请转介执业税务师或律师。涉税计算由本地确定性引擎产出（大模型不直接算税），实际申报前请核对适用条件与属地口径。
