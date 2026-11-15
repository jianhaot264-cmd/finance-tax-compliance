# -*- coding: utf-8 -*-
"""抓取三处页面截图 + dump 文本，定位英文/符号/排版问题"""
import asyncio
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8777"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True)
        ctx = await b.new_context(viewport={"width": 1440, "height": 900},
                                  device_scale_factor=1)
        page = await ctx.new_page()
        await page.goto(BASE, wait_until="networkidle")
        await page.wait_for_timeout(800)

        # 截图1：对话页 welcome
        await page.screenshot(path="shot1_chat.png")
        txt = await page.inner_text("body")
        with open("dump1_chat.txt", "w", encoding="utf-8") as f:
            f.write(txt)
        print("=== 对话页文本（前 2500 字）===")
        print(txt[:2500])

        # 截图2：概念面板（用户说太拥挤不能滑动）
        await page.click("#concept-trigger")
        await page.wait_for_timeout(600)
        await page.screenshot(path="shot2_concept.png")
        with open("dump2_concept.txt", "w", encoding="utf-8") as f:
            f.write(await page.inner_text("#concept-overlay"))
        # 检查概念面板是否可滚动
        scroll_info = await page.evaluate("""() => {
          const ov = document.querySelector('#concept-overlay .concept-panel');
          const list = document.querySelector('#concept-list');
          const det = document.querySelector('#concept-detail');
          const r = (el) => el ? {sh: el.scrollHeight, ch: el.clientHeight, ov: el.scrollHeight > el.clientHeight + 2} : null;
          return {panel: r(ov), list: r(list), detail: r(det),
                  panelOverflow: ov ? getComputedStyle(ov).overflow : null,
                  listOverflow: list ? getComputedStyle(list).overflowY : null,
                  detailOverflow: det ? getComputedStyle(det).overflowY : null};
        }""")
        print("\n=== 概念面板滚动状态 ===")
        print(scroll_info)
        await page.evaluate("document.querySelector('#concept-overlay').hidden = true")

        # 截图3：法规详情（点击第一个条目）
        await page.click('[data-tab="kb"]')
        await page.wait_for_timeout(500)
        item = await page.query_selector(".kb-item")
        if item:
            await item.click(force=True)
            await page.wait_for_timeout(500)
        await page.screenshot(path="shot3_kb.png")
        with open("dump3_kb.txt", "w", encoding="utf-8") as f:
            f.write(await page.inner_text("#kb-detail"))
        print("\n=== 法规详情文本（前 2000 字）===")
        print((await page.inner_text("#kb-detail"))[:2000])

        await b.close()

if __name__ == "__main__":
    asyncio.run(main())
