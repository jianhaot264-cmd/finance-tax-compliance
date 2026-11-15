# -*- coding: utf-8 -*-
"""补充扫描：概念详情 / 问答结果 / 深度解读"""
import asyncio, re
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8777"
BANNED = [
    r"\*\*", r"C\d{2}\b", r"\d{2}-\d{2}\.\d+", r"A 层|B1 层|B2 层",
    r"信任分|置信度", r"硬闸", r"kb_version|v15", r"stage_trace|编排轨迹",
    r"query_log", r"元概念", r"非法规原文", r"11 字段|11项",
    r"精编答案库", r"条目ID|条目 ID", r"赵审计", r"生产级",
    r"双源核验|单源待复核|汇编/参考层",
]

async def scan(page, name):
    text = await page.inner_text("body")
    found = []
    for pat in BANNED:
        if re.search(pat, text):
            found.append(f"  [{pat}] -> {re.findall(pat, text)[:3]}")
    if found:
        print(f"\n❌ {name}:")
        for f in found: print(f)
    else:
        print(f"✅ {name}")
    return not found

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True)
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        page = await ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        ok = True

        await page.goto(BASE, wait_until="networkidle")
        await page.wait_for_timeout(800)

        # 概念详情
        await page.click("#concept-trigger")
        await page.wait_for_timeout(600)
        items = await page.query_selector_all(".concept-item")
        print(f"概念列表数量: {len(items)}")
        if items:
            await items[0].click(force=True)
            await page.wait_for_timeout(500)
            ok &= await scan(page, "概念详情")
            # 测试相关条目链接可点击
            rel = await page.query_selector(".rel-link")
            if rel:
                print("  找到相关条目链接 ✅")
            else:
                print("  未找到相关条目链接（可能该概念无关联）")
        # 关闭面板
        await page.evaluate("document.querySelector('#concept-overlay').hidden = true")

        # 标准问答
        inp = await page.query_selector("#chat-input")
        print(f"输入框: {inp is not None}")
        if inp:
            await inp.fill("小规模纳税人增值税税率是多少")
            await page.wait_for_timeout(200)
            send = await page.query_selector("#chat-send")
            if send:
                await send.click(force=True)
                await page.wait_for_timeout(3000)
                ok &= await scan(page, "标准问答结果")
                # 截图看结果
                await page.screenshot(path="scan_answer.png", full_page=False)

        if errors:
            print(f"\n⚠️ JS 错误: {errors[:3]}")
            ok = False

        await b.close()
        print(f"\n{'✅ 补充扫描全部通过' if ok else '❌ 补充扫描发现问题'}")
        return 0 if ok else 1

if __name__ == "__main__":
    exit(asyncio.run(main()))
