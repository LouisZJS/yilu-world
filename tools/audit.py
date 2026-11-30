# -*- coding: utf-8 -*-
"""用 Playwright + 系统 Edge 做移动端截图与横向溢出检查。"""
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8765"
PAGES = {
    "home": "/",
    "post": "/post/2026-11-30-2030-ck.html",
    "column": "/column/qianyan.html",
    "topic": "/topic/ai.html",
    "archive": "/archive/index.html",
    "briefs": "/briefs.html",
}

JS = """() => {
  const w = window.innerWidth;
  const bad = [...document.querySelectorAll('*')].map(el => {
    const r = el.getBoundingClientRect();
    return {tag: el.tagName, cls: el.className && el.className.toString().slice(0,40),
            right: Math.round(r.right), width: Math.round(r.width)};
  }).filter(x => x.right > w + 1).slice(0, 8);
  return {vw: w, scrollW: document.documentElement.scrollWidth, bodyW: document.body.scrollWidth, bad};
}"""

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    for width, dpr, tag in [(390, 2, "m"), (768, 1, "t"), (1280, 1, "d")]:
        ctx = browser.new_context(viewport={"width": width, "height": 900},
                                  device_scale_factor=dpr, is_mobile=(width < 500),
                                  has_touch=(width < 500))
        page = ctx.new_page()
        for name, path in PAGES.items():
            page.goto(BASE + path, wait_until="load")
            page.wait_for_timeout(400)
            m = page.evaluate(JS)
            flag = "OVERFLOW" if m["scrollW"] > m["vw"] else "ok"
            print(f"{tag} {name:8s} vw={m['vw']} scroll={m['scrollW']} {flag}")
            for b in m["bad"]:
                print(f"    {b['tag']}.{b['cls']} right={b['right']} w={b['width']}")
            if tag == "m" and name in ("home", "post", "briefs"):
                page.screenshot(path=f"_preview/mobile-{name}.png", full_page=False)
        ctx.close()
    browser.close()
