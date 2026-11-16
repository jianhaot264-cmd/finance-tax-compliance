#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G6 首屏性能：/api/kb 次数=1，网络实际传输 ≤1.5MB，FCP ≤1s（localhost）。"""
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8777"

def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        cdp = ctx.new_cdp_session(pg)
        cdp.send("Network.enable")
        urls, finished = {}, {}
        cdp.on("Network.requestWillBeSent", lambda e: urls.__setitem__(
            e["requestId"], e["request"]["url"]))
        cdp.on("Network.loadingFinished", lambda e: finished.__setitem__(
            e["requestId"], e.get("encodedDataLength", 0)))
        pg.goto(BASE + "/", wait_until="networkidle")
        pg.wait_for_timeout(2200)
        total = sum(finished.values())
        kb_count = sum(1 for u in urls.values() if "/api/kb" in u)
        fcp = pg.evaluate("""() => {
            const p = performance.getEntriesByType('paint').find(x => x.name === 'first-contentful-paint');
            return p ? p.startTime : -1;
        }""")
        print(f"/api/kb 请求次数: {kb_count}")
        print(f"网络实际传输: {total/1024/1024:.2f} MB (encodedDataLength)")
        print(f"FCP: {fcp:.0f} ms")
        ok = kb_count == 1 and total <= 1.5 * 1024 * 1024 and 0 <= fcp <= 1000
        print("G6 首屏:", "PASS" if ok else "FAIL")
        b.close()
        return 0 if ok else 1

if __name__ == "__main__":
    exit(main())
