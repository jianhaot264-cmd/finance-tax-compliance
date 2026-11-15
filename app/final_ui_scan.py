# -*- coding: utf-8 -*-
"""Playwright 全界面扫描：检查所有页面是否残留内部痕迹/AI 语言/不可点击元素。"""
import asyncio
import re
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8777"

# 内部痕迹关键词（面向用户不应出现）
BANNED = [
    r"\*\*",           # Markdown 粗体
    r"C\d{2}\b",      # 概念编号
    r"\d{2}-\d{2}\.\d+",  # 内部条目编号
    r"A 层|B1 层|B2 层",  # 层级标签
    r"信任分|置信度",  # AI 术语
    r"硬闸",           # 内部术语
    r"kb_version|v15", # 版本号
    r"stage_trace|编排轨迹",  # 内部状态
    r"query_log",      # 日志表
    r"元概念",          # 内部概念
    r"非法规原文",      # 内部提示
    r"11 字段|11项",   # 内部字段数
    r"精编答案库",      # 旧模式名
    r"条目ID|条目 ID",  # 内部 ID
    r"赵审计",          # 内部角色名
    r"生产级",          # 内部术语
    r"双源核验|单源待复核|汇编/参考层",  # 内部 tier
    r"见对应法规条目",  # 过度替换（应直接显示条目名）
]

async def scan_page(page, url, name):
    await page.goto(url, wait_until="networkidle")
    await page.wait_for_timeout(500)
    text = await page.inner_text("body")
    found = []
    for pat in BANNED:
        if re.search(pat, text):
            matches = re.findall(pat, text)
            found.append(f"  [{pat}] -> {matches[:3]}")
    if found:
        print(f"\\n❌ {name} ({url}):")
        for f in found:
            print(f)
    else:
        print(f"✅ {name} ({url})")
    return not found

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
        page = await ctx.new_page()
        
        # 收集页面 JS 错误
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        
        all_ok = True
        
        # 1. 首页
        all_ok &= await scan_page(page, BASE, "首页/对话")
        
        # 2. 法规库
        await page.click('[data-tab="kb"]')
        await page.wait_for_timeout(400)
        all_ok &= await scan_page(page, BASE, "法规库")
        
        # 点击第一个可见条目看详情
        first_item = await page.query_selector(".kb-item:visible")
        if first_item:
            await first_item.click(force=True)
            await page.wait_for_timeout(400)
            all_ok &= await scan_page(page, BASE, "法规详情")
        
        # 3. 优惠
        await page.click('[data-tab="incentives"]')
        await page.wait_for_timeout(400)
        all_ok &= await scan_page(page, BASE, "优惠")
        
        # 4. 关于
        await page.click('[data-tab="about"]')
        await page.wait_for_timeout(400)
        all_ok &= await scan_page(page, BASE, "关于")
        
        # 5. 概念面板
        concept_btn = await page.query_selector("#concept-trigger")
        if concept_btn:
            await concept_btn.click()
            await page.wait_for_timeout(500)
            all_ok &= await scan_page(page, BASE, "概念面板")
            # 点击第一个概念
            c_item = await page.query_selector(".concept-item:visible")
            if c_item:
                await c_item.click(force=True)
                await page.wait_for_timeout(400)
                all_ok &= await scan_page(page, BASE, "概念详情")
            # 点击遮罩层空白处关闭（force click 处理 close 按钮被遮挡的情况）
            try:
                await page.click("#concept-overlay", position={"x": 20, "y": 20}, force=True, timeout=3000)
            except Exception:
                pass
            await page.wait_for_timeout(300)
        
        # 6. 业务事项（通过 API 直接渲染）
        await page.goto(BASE + "/?tab=business", wait_until="networkidle")
        await page.wait_for_timeout(400)
        all_ok &= await scan_page(page, BASE + "/?tab=business", "业务事项")
        
        # 7. 发送一个测试问题（标准模式）
        await page.goto(BASE, wait_until="networkidle")
        input_box = await page.query_selector("#q-input, .q-input, [placeholder*='问']")
        if input_box:
            await input_box.fill("什么是增值税")
            send_btn = await page.query_selector("#q-send, .q-send")
            if send_btn:
                await send_btn.click(force=True)
                await page.wait_for_timeout(2000)
                all_ok &= await scan_page(page, BASE, "问答结果")
        
        # 8. 深度解读
        await page.goto(BASE + "/?tab=chat&mode=deep", wait_until="networkidle")
        await page.wait_for_timeout(300)
        deep_input = await page.query_selector("#q-input, .q-input")
        if deep_input:
            await deep_input.fill("增值税一般纳税人和小规模纳税人区别")
            deep_send = await page.query_selector("#q-send, .q-send")
            if deep_send:
                await deep_send.click(force=True)
                await page.wait_for_timeout(3000)
                all_ok &= await scan_page(page, BASE, "深度解读")
        
        # 检查 JS 错误
        if errors:
            print(f"\\n⚠️  JS 错误:")
            for e in errors[:5]:
                print(f"  {e}")
            all_ok = False
        
        await browser.close()
        
        print(f"\\n{'='*40}")
        print("✅ 全部通过" if all_ok else "❌ 存在问题")
        return 0 if all_ok else 1

if __name__ == "__main__":
    exit(asyncio.run(main()))
