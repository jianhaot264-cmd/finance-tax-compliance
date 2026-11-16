# 闭环收尾报告 · 2026-11-16

## 一、本轮最重要发现：交付包曾是旧版

清理时对比发现 `E:\workbuddy-data\finance-tax-compliance-local`（顶层交付包）的 app 仍是 **P0 之前的旧代码**：
缺 `safety.py`、无 `need_params`、缺全部新增测试。原因：此前同步命令写到了主仓内的同名副本
`finance-tax-compliance/finance-tax-compliance-local`，而非顶层交付包。

**已修复**：主仓 `app/*.py`、`tax_calc/*`、`static/*`、`kb.json` 等全量同步到顶层交付包；
README、docs/METRICS.md、7 份核心报告一并同步；删除交付包内旧 DB，做无 DB 冷启动验收。

**交付包冷启动证据**：
```
build_v5.py → article_text: 645
/api/meta → 财税合规问答系统 v15.0，entries 472，rules 109
test_calc.py 35/35 · test_calc_nl.py 68/68 · test_safety.py PASS · test_citation.py 20/20
```

主仓内的重复副本 `finance-tax-compliance-local/`（680K，且内容不完整）已移出，消除"改一份、看另一份"的隐患。

## 二、文件处置清单

### 保留（交付与运维必需）
| 位置 | 内容 |
|---|---|
| `app/` | 源码、kb.json、concepts、db、static、全部测试 |
| `knowledge-base/` | corpus + manifest（冷启动重建链） |
| `docs/METRICS.md` | 指标定义与禁止表述 |
| `reports/` 8 份 | final、baseline、blind-eval、citation v1/v2/review、EVALUATION-REPORT、eval-report-v5.json |
| `finance-tax-compliance-local/`（顶层） | 自包含交付包（start.bat + run_local.py + knowledge-base） |
| `backups/` | 最新基线 zip + 最新 DB 快照各 1 份 |
| `dist-skillhub/` | SkillHub 发布包 |
| `Dockerfile`、`docker-compose.yml`、`.github/` | 部署与 CI |

### 归档（保留证据，不删）
- `reports/archive/`：41 份 2026-11-05～11-15 的历史审计/升级/交付报告
- `docs/handoff-archive/`：8 份 v9–v14 交接单、旧 `start-qa.bat`
- `app/kb-pre-enrich-2026-11-07.json` 等中间产物 → 回收站

### 移入回收站（可逆）
位置：`E:\workbuddy-data\_trash\2026-11-16\`（项目外，共 120M）
- 14 份旧 baseline zip + 30 项旧 DB/旧启动脚本备份
- `__pycache__`、全部 `app/logs/*.log`（0 字节或单次运行日志）
- 交付包旧 DB（`pkg-old-db-2026-11-16.db`）
- 主仓内重复副本 `dup-local-copy`

> 回收站保留可恢复性；确认无需要后可直接删除 `_trash\2026-11-16`。

## 三、体积变化

| 项 | 清理前 | 清理后 |
|---|---|---|
| 主仓（含 app/backups/reports 等） | 157 M | **46 M** |
| 其中 backups | 121 M | 12 M |
| 其中 reports | 3.1 M | 3.0 M（41 份转入 archive） |
| 项目内临时目录 | — | 0（回收站移至项目外） |

## 四、最终质量状态（与 `final-2026-11-16.md` 一致）

| 门槛 | 结果 |
|---|---|
| G1 计算模块 | 35/35 ✅ |
| G2 计算 NL | 68/68，高置信错算 0 ✅ |
| G3 安全边界 | 应拒未拒 0 / 误拒 0 / 误弃答 0 / 领域外注入 0 ✅ |
| G4 引用支持结论 | 人工 v2 14/14 + 机审 14 支撑 2 诚实回退 ✅（附条件） |
| G5 分层评测 | 176 条非同源集，自动题退出质量指标 ✅ |
| G6 首屏 | 0.87MB / `/api/kb` 1 次 / FCP 164ms ✅ |
| G7 API 安全 | 14/14 ✅ |
| G8 冷启动 | 主仓与交付包双通道验证，645 法条重建 ✅ |
| G9 文档 | README 数字自动生成、METRICS 定义、过度表述已降级 ✅ |
| G10 回归 | 248 项全过；eval 188 题 0 未达标 ✅ |

## 五、仍未完成（不假装闭环）

1. **2 条检索召回缺口**：`发票丢失怎么办`、`小规模开票免征` 合成器只能诚实回退，需改善召回。
2. **赊销收入**：合成句只到"权责发生制"，未精确到"分期收款按收款日"。
3. **双人复核**：目前是"人工标注 + 机审脚本"，非第三方双人。
4. **E2E 19 项**：Playwright 端到端未纳入 CI。
5. **P2 工程项**：server.py 仍 2700+ 行单文件；Pydantic/Next.js 化未启动；交付包构建未自动化（本轮为手工同步，正是旧包问题的根因）。

## 六、使用方式

```
双击 E:\workbuddy-data\finance-tax-compliance-local\start.bat
→ http://127.0.0.1:8777/
```
首次运行自动构建本地索引；无需联网、无需密钥。云端模型为可选增强，可在设置中勾选「仅本地」。
