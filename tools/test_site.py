# -*- coding: utf-8 -*-
"""站内链接 + 搜索功能自检。"""
from urllib.parse import urljoin, urlparse
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8765"
PAGES = ["/", "/briefs.html", "/archive/index.html", "/about.html",
         "/post/2026-11-30-2030-ck.html", "/column/qianyan.html", "/topic/ai.html",
         "/2026/11/30/index.html"]

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    for path in PAGES:
        page.goto(BASE + path, wait_until="load")
        links = page.eval_on_selector_all(
            "a[href], img[src], script[src], link[href]",
            "els => els.map(e => e.getAttribute('href') || e.getAttribute('src'))")
        bad = []
        seen = set()
        for href in links:
            if not href or href.startswith(("#", "mailto:", "javascript:")):
                continue
            url = urljoin(BASE + path, href)
            if urlparse(url).netloc not in ("127.0.0.1:8765",):
                continue
            if url in seen:
                continue
            seen.add(url)
            r = ctx.request.get(url)
            if r.status >= 400:
                bad.append((r.status, href))
        print(f"{path:44s} links={len(seen):3d} broken={len(bad)}")
        for s, h in bad[:5]:
            print(f"   {s} {h}")

    # 搜索
    page.goto(BASE + "/post/2026-11-30-2030-ck.html", wait_until="load")
    page.keyboard.press("Control+k")
    page.wait_for_timeout(300)
    page.fill(".search-box input", "OpenAI")
    page.wait_for_timeout(400)
    n = page.eval_on_selector_all(".sr", "els => els.length")
    first = page.eval_on_selector(".sr", "el => el.getAttribute('href')") if n else None
    print(f"search 'OpenAI': {n} results, first={first}")
    if n:
        page.click(".sr")
        page.wait_for_timeout(300)
        print("after click:", page.url)
    b.close()
