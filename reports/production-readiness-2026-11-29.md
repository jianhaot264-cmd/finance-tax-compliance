# 生产级交付说明（2026-11-29）

## 一、当前可交付状态

| 维度 | 状态 | 证据 |
|---|---|---|
| 知识库 | **519 条 / v16.0**；跨境 45 条中 **A 34 / B1 11** | `app/kb.json`、`/api/meta` |
| 计算引擎 | G1 35/35、G2 68/68（高置信错算 0） | `test_calc.py`、`test_calc_nl.py` |
| 安全边界 | G3 PASS（应拒未拒 0 / 误拒 0 / 误弃答 0 / 领域外注入 0） | `test_safety.py` |
| 引用支持 | G4 结构 20/20；机器双通道无分歧 | `test_citation.py`、`review_citations.py` |
| 上下文 | 4/4 | `test_context.py` |
| API 安全 | 14/14 | `test_api_security.py` |
| 端到端 | 83/83（SKIP 5，云端跨域 403，原因已列） | `e2e-test.py` |
| 台账/外部/业务 | trust 24/24、audit 32/32、external 37/37、business 9/9 | 对应测试 |
| 评测 | 188 题 **0 未达标** | `eval_kb.py` |
| 交付包 | 57 文件 / 0 缺失 / 0 不一致 / 冷启动 OK（645 法条） | `build_package.py` |
| 云端 | **A29 在线可用**：`/api/meta` 0.33s、`/api/kb` 0.77s、首屏 17.6s、问答正确 | 11-24 部署 |
| GitHub | **main = ba1eb6e**，远端与本地哈希一致 | `git ls-remote` |
| SkillHub | 2.0.2 已上架（描述不写死条数） | `skillhub search` |

## 二、剩余 11 条 B1（不是遗漏，是取证成本边界）

- **10 条各州立法**：58.6 实体关联、58.7 经济关联门槛、58.8 MF 法案、58.9 注册与申报频率、
  58.10 转售证书、58.11 VDA、58.14 州所得税、58.17 各州税率差异、58.22 州税务局问询、58.24 计税基础。
  这 10 条描述的是"各州法律"，**没有单一官方 URL**；逐州取证需 50 州 × N 项，且州法常变。
  当前答案会标注"需按州核验"，并给官方查询入口。
- **1 条联邦**：58.18（19 CFR Part 177 预裁定）。eCFR 对自动化访问全面限制（返回 Request Access 页），
  GPO 汇编中该 part 未提供独立 PDF，故无法取得可核验的第二源。

## 三、网络故障与处置（本轮新发现）

**现象**：GitHub SSH/HTTPS 均被重置（`Connection reset by 198.18.0.x`），部署上传也间歇 ECONNRESET。

**根因**：`tun0 sing-tun` 适配器残留（sing-box 已退出，但默认路由仍指向 172.19.0.2），
且 DNS 被 fake-ip 劫持（github.com → 198.18.0.49）。表现为"网络时好时坏"：普通站点可能命中缓存可用，
GitHub/上传这类需要新连接的一律被断。

**已完成的绕过（不需管理员）**：
1. 用 DoH 取真实解析：`curl --interface <WLAN_IP> "https://223.5.5.5/resolve?name=github.com&type=A"` → 57.155.223.240；
2. 源绑定绕过 TUN：`ssh -b <WLAN_IP> ... git@<真实IP>`，认证成功；
3. 推送：`GIT_SSH_COMMAND="ssh -b <WLAN_IP> -o StrictHostKeyChecking=no" git push git@<真实IP>:jianhaot264-cmd/finance-tax-compliance.git main`
   → `cdeaad6..ba1eb6e main -> main`，远端哈希与本地一致。

**根治（需要管理员权限，一次即可）**：
```
Disable-NetAdapter -Name "tun0" -Confirm:$false
```
或重新启动一次代理软件让其重建 TUN。禁用后 WLAN 默认路由仍在，不影响正常上网。

## 四、下一步只需三件事

1. **云端同步 A34**：包已就绪（44 文件/4.7MB）；网络窗口合适时重发一次，链接不变。
2. **云端 LLM 增强（Hy4）**：需打开云端页面人工确认（本机跨域 403 看不到）。
3. **若要继续升 A**：58.18 需找 eCFR 的替代可访问镜像（如 govinfo 的 CFR 年度版其它分卷）；
   各州 10 条建议按"重点州（CA/NY/TX/FL）+ 联邦汇总"分批取，每批 2–3 条。
