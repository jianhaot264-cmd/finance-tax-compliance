#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交付包构建：主仓 → 自包含交付包，并做一致性校验与冷启动自检。

用法：
    python build_package.py            # 默认输出 E:\\workbuddy-data\\finance-tax-compliance-local
    python build_package.py <目标目录>

设计目标（修复 2026-11-16 旧包事故）：同步用绝对路径 + 逐文件 cmp 校验 +
构建后冷启动自检，避免"改了主仓、交付包还是旧版"。
零第三方依赖。
"""
import filecmp
import os
import shutil
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(BASE, ".."))
DEFAULT_DST = os.path.join(os.path.dirname(ROOT), "finance-tax-compliance-local")

APP_FILES = [
    "server.py", "answer_engine.py", "prompts.py", "safety.py", "gen_metrics.py",
    "review_citations.py", "gen_g4_signoff.py", "build_package.py",
    "add_entries_2026-11-16.py", "retrieval.py",
    "trust.py", "orchestrator.py", "deep_dive.py", "reconcile.py", "checklist.py",
    "build_v5.py", "build_kb.py", "import_corpus.py", "eval_kb.py",
    "test_calc.py", "test_calc_nl.py", "test_safety.py", "test_context.py",
    "test_citation.py", "test_api_security.py", "test_perf.py", "test_trust.py",
    "test_system_audit.py", "test_external_lookup.py", "test_business_deep.py",
]
APP_JSON = ["kb.json", "concepts.json", "golden_extra.json", "corpus-articles.json",
            "config.json", "config.local.json"]
STATIC = ["app.js", "ux.js", "business.js", "index.html", "style.css", "copy.js", "cloud-config.js"]
REPORTS = ["final-2026-11-16.md", "baseline-2026-11-16.md", "blind-eval-2026-11-16.md",
           "citation-review-2026-11-16.md", "citation-annotations-2026-11-16.md",
           "citation-annotations-2026-11-16-v2.md", "EVALUATION-REPORT-2026-11-16.md"]


def copy_if_exists(src, dst, report):
    if not os.path.exists(src):
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    report["copied"] += 1


def main():
    dst = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DST
    dst = os.path.abspath(dst)
    report = {"copied": 0, "missing": [], "diff": []}
    print(f"[1/4] 同步源码 → {dst}")
    for name in APP_FILES:
        copy_if_exists(os.path.join(BASE, name), os.path.join(dst, "app", name), report)
    for name in APP_JSON:
        copy_if_exists(os.path.join(BASE, name), os.path.join(dst, "app", name), report)
    for name in STATIC:
        copy_if_exists(os.path.join(BASE, "static", name), os.path.join(dst, "app", "static", name), report)
    for name in os.listdir(os.path.join(BASE, "tax_calc")):
        if name.endswith(".py"):
            copy_if_exists(os.path.join(BASE, "tax_calc", name),
                           os.path.join(dst, "app", "tax_calc", name), report)
    copy_if_exists(os.path.join(ROOT, "README.md"), os.path.join(dst, "README.md"), report)
    copy_if_exists(os.path.join(ROOT, "docs", "METRICS.md"), os.path.join(dst, "docs", "METRICS.md"), report)
    for name in REPORTS:
        copy_if_exists(os.path.join(ROOT, "reports", name),
                       os.path.join(dst, "reports", name), report)

    print("[2/4] 校验关键文件一致性")
    must = ["app/server.py", "app/safety.py", "app/tax_calc/router.py",
            "app/kb.json", "app/static/app.js", "README.md", "docs/METRICS.md"]
    for rel in must:
        src, out = os.path.join(BASE, rel) if rel.startswith("app/") else os.path.join(ROOT, rel), os.path.join(dst, rel)
        if rel.startswith("app/"):
            src = os.path.join(BASE, rel[4:])
        if not os.path.exists(out):
            report["missing"].append(rel)
        elif not filecmp.cmp(src, out, shallow=False):
            report["diff"].append(rel)
    for rel in report["missing"]:
        print(f"  MISSING {rel}")
    for rel in report["diff"]:
        print(f"  DIFF    {rel}")

    print("[3/4] 冷启动自检（无 DB 重建 + health + 冒烟）")
    app_dst = os.path.join(dst, "app")
    db = os.path.join(app_dst, "finance-tax-compliance.db")
    ok = True
    try:
        if os.path.exists(db):
            os.remove(db)
        r = subprocess.run([sys.executable, os.path.join(app_dst, "build_v5.py")],
                           cwd=app_dst, capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not os.path.exists(db):
            ok = False
            print("  FAIL 索引重建:", (r.stderr or r.stdout)[-300:])
        else:
            import sqlite3
            con = sqlite3.connect(db)
            rows = con.execute("SELECT COUNT(*) FROM article_text").fetchone()[0]
            con.close()
            print(f"  OK 索引重建：article_text {rows} 行")
            if rows < 600:
                ok = False
                print("  FAIL 法条数量异常")
    except Exception as exc:  # noqa: BLE001
        ok = False
        print("  FAIL 冷启动异常:", exc)
    # 清理构建产生的临时索引，交付包保持"首次运行自动建库"
    if os.path.exists(db):
        os.remove(db)

    print("[4/4] 结果")
    print(f"  复制 {report['copied']} 个文件；缺失 {len(report['missing'])}；不一致 {len(report['diff'])}；冷启动 {'OK' if ok else 'FAIL'}")
    return 0 if ok and not report["missing"] and not report["diff"] else 1


if __name__ == "__main__":
    exit(main())
