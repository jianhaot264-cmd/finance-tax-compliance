# -*- coding: utf-8 -*-
"""视觉终检：Playwright 截图主页面/详情/概念面板 + 全界面违禁词/残留扫描。"""
import re, sys, json, urllib.request, subprocess, time, os

PORT = 8877
BASE = f"http://127.0.0.1:{PORT}"
ROOT = os.path.dirname(os.path.abspath(__file__))
PY = r"C:\Users\aa152\AppData\Local\Programs\Python\Python312\python.exe"

def wait_up(timeout=30):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if urllib.request.urlopen(f"{BASE}/api/health", timeout=1).status == 200:
                return True
        except Exception:
            time.sleep(0.5)
    return False

proc = subprocess.Popen([PY, "server.py", str(PORT)], cwd=ROOT,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if not wait_up():
    proc.kill(); sys.exit("server failed to start")

from playwright.sync_api import sync_playwright
os.makedirs(os.path.join(ROOT, "qa-screenshots"), exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(BASE + "/", wait_until="networkidle")
    pg.wait_for_timeout(800)
    pg.screenshot(path=os.path.join(ROOT, "qa-screenshots", "final-main.png"))

    # 打开法规详情
    pg.evaluate("() => { const el = document.querySelector('.art-item, .kb-item, [data-art], .result-item'); }")
    detail_opened = pg.evaluate("() => typeof openDetail === 'function'")
    # 通过 UI 点击第一条结果
    try:
        pg.click(".art-item", timeout=2000)
        pg.wait_for_timeout(500)
    except Exception:
        try:
            pg.click(".kb-item", timeout=1500)
            pg.wait_for_timeout(500)
        except Exception:
            pass
    pg.screenshot(path=os.path.join(ROOT, "qa-screenshots", "final-detail.png"))

    # 概念面板
    try:
        pg.click(".concept-chip, .concept-tag, #conceptBtn, .open-concepts", timeout=2000)
        pg.wait_for_timeout(600)
        pg.screenshot(path=os.path.join(ROOT, "qa-screenshots", "final-concepts.png"))
    except Exception:
        print("concept panel not opened via click")

    # 全文扫描违禁残留
    banned = re.compile(r"(\*\*|tier|层级|条目ID|关联条目|BM25|FTS5|RRF|query_log|Recall|MRR|COMPLIANCE|WORKBENCH|C\d{2}(?!\d)|v\d+\.\d+|Hy3|GLM|价格系数|0\.0\d+x|生产级)")
    issues = pg.evaluate("""() => {
      const out = [];
      const txt = document.body.innerText;
      return txt;
    }""")
    body_text = issues
    found = banned.findall(body_text)
    print("BANNED FOUND:", sorted(set(found)) if found else "NONE")

    # 检查 ** 在 DOM 文本中
    stars = body_text.count("**")
    print("literal ** count:", stars)

    # 溢出检测
    overflow = pg.evaluate("""() => {
      const bad = [];
      document.querySelectorAll('*').forEach(el => {
        const cs = getComputedStyle(el);
        if (cs.overflow === 'hidden' || cs.overflowX === 'hidden') {
          if (el.scrollWidth > el.clientWidth + 2 && el.clientHeight > 20) {
            bad.push(el.className.toString().slice(0, 60) + ' | sw=' + el.scrollWidth + ' cw=' + el.clientWidth);
          }
        }
      });
      return bad.slice(0, 10);
    }""")
    print("OVERFLOW ELEMENTS:", overflow if overflow else "NONE")
    b.close()

proc.terminate()
print("DONE")
