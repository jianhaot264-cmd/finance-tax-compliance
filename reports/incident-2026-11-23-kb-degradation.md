# 事故记录：kb.json 退化与跨境 WIP 混入提交（2026-11-23）

## 一、现象

1. `app/kb.json` 从 474 条 / v15.1（含 entry_type/fields/信源）变为 **519 条 / v16.1，entry_type 全部为 None**。
2. 服务 `/api/health` 返回 000（进程已退出）。
3. `eval_kb.py` 出现 1 题未达标（`A-treaty-rate` 角色分诊）。
4. 一次提交（本应只含 SkillHub 改动）带入了 38 文件 / 17,621 行，含 18 个 `.bak` 与跨境新代码。

## 二、根因

- **11-21～11-22 的跨境推进（57/58 两个新主题文件、semantic 检索、云部署 PORT）未经 enrich 就重跑了知识库构建**，
  `build_kb.py` 输出骨架条目（无 entry_type/fields），把 enrich 层字段冲掉——与 2026-11-16 同一类事故。
- 这批改动当时未提交、未测试；本轮 SkillHub 提交时被 `git add -A` 一并纳入。
- `server.py` 的新规则 refs 指向 `57-57.4/57-57.5`，与 474 版知识库不匹配，导致跨境题走强制检索后分诊变化。

## 三、处置（已完成）

| 动作 | 结果 |
|---|---|
| 恢复 kb.json | `git checkout c8276ee -- app/kb.json` → 474 条 / v15.1，entry_type 分布正常 |
| 回滚代码 | server / retrieval / answer_engine / build_kb / trust 回 20 日稳定版；PORT 云部署改动暂缓 |
| 清理误入库 | 18 个 `.bak*` 移出仓库；`semantic.py` / `build_semantic.py` / `semantic_map.json` 移出 |
| 备份 WIP | `_trash-2026-11-23/crossborder-wip/`：57/58 md、semantic 三件套、代码补丁 `code-knowledge.patch`、519 骨架 kb 副本 |
| 验证 | 服务 v15.1/474 health 200；G1 35/35、G2 68/68、G3 PASS、eval 188 题 **0 未达标** |

## 四、待办（跨境功能恢复路径）

1. 先补 `enrich_kb.py` 对 57/58 的处理能力（生成 entry_type/fields/doc_no/信源/核验），再重跑构建；
2. 构建后必须校验：`len(entries)` 增加、`entry_type` 无 None、`/api/business-cases` 30 条、G1-G4 全绿；
3. 恢复 `server.py` 的 PORT 环境变量与 `CROSSBORDER_RE`（补丁在 `code-knowledge.patch`），
   并把规则 refs 指向迁移后的真实条目 id；
4. 把「构建后 entry_type 无 None」写成 CI 断言，防止第三次同因事故。

## 五、纪律（写死）

- **禁止** `git add -A` 直接提交；提交前必须 `git status --short` 逐项确认，尤其 `.bak` / 临时文件。
- **禁止**在未提交、未测试的 WIP 分支上跑 `build_kb.py`（它会覆盖 `kb.json`）。
- 知识库重建的唯一安全路径：`import_corpus.py` → `build_kb.py` → **`enrich_kb.py`** → `build_v5.py`，
  且每步后校验 `entry_type` 与条目数。
