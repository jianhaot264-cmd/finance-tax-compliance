# -*- coding: utf-8 -*-
"""验证修复效果：截图三个页面 + 检查英文残留"""
import asyncio, re
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8777"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True)
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        page = await ctx.new_page()
        await page.goto(BASE, wait_until="networkidle")
        await page.wait_for_timeout(800)

        # 截图1：对话页
        await page.screenshot(path="verify1_chat.png")
        text = await page.inner_text("body")

        # 检查英文残留（用户可见文本中的英文单词）
        en = re.findall(r'\b[A-Za-z][A-Za-z0-9.-]{1,}\b', text)
        en = [x for x in en if x not in ('Ctrl','K','Enter','Shift','Esc','Hy3','Hy4','Auto')]
        print("对话页英文残留:", sorted(set(en))[:20])

        # 截图2：概念面板
        await page.click("#concept-trigger")
        await page.wait_for_timeout(500)
        await page.screenshot(path="verify2_concept.png")
        ct = await page.inner_text("#concept-overlay")
        en2 = re.findall(r'\b[A-Za-z][A-Za-z0-9.-]{1,}\b', ct)
        print("概念面板英文残留:", sorted(set(en2))[:20])
        # 检查滚动
        scrollable = await page.evaluate("""() => {
          const l = document.querySelector('#concept-list');
          return l && l.scrollHeight > l.clientHeight + 2;
        }""")
        print("概念列表可滚动:", scrollable)
        await page.evaluate("document.querySelector('#concept-overlay').hidden = true")

        # 截图3：法规详情
        await page.click('[data-tab="kb"]')
        await page.wait_for_timeout(400)
        item = await page.query_selector(".kb-item")
        if item:
            await item.click(force=True)
            await page.wait_for_timeout(400)
        await page.screenshot(path="verify3_kb.png")
        kt = await page.inner_text("#kb-detail")
        en3 = re.findall(r'\b[A-Za-z][A-Za-z0-9.-]{1,}\b', kt)
        print("法规详情英文残留:", sorted(set(en3))[:20])

        await b.close()

if __name__ == "__main__":
    asyncio.run(main())
