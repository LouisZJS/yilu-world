# -*- coding: utf-8 -*-
"""静态站生成器（零第三方依赖）。

    python build.py            # 输出到 dist/
    python serve.py            # 本地预览 http://127.0.0.1:8765

数据全部来自 data/posts/*.json 与 data/briefs/*.json，页面不存正文副本。
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"

SITE = {
    "name": "驿路看世界",
    "tagline": "不追热闹 · 只解释为什么发生",
    "desc": "每天挑几条真正重要的新闻，说清它为什么发生、跟你有什么关系。",
    # 上线时把 base 改成正式域名（或设置环境变量 SITE_BASE）；RSS / sitemap / og:image 用它拼绝对地址
    "base": os.environ.get("SITE_BASE", "https://example.com"),
}

COLUMNS = {
    "CZD": {"name": "财知道", "slug": "caizhidao", "en": "MONEY",
            "desc": "政策、退市、财报、利率、大宗。冷静、给数字、不预测涨跌。",
            "cta": "每个交易日早上 8 点，一条新闻讲清一件事。"},
    "QY": {"name": "前沿", "slug": "qianyan", "en": "FRONTIER",
           "desc": "AI、芯片、航天、生物、新材料。讲原理，也给类比。",
           "cta": "技术圈的大事，我先看懂，再讲给你。"},
    "CK": {"name": "此刻", "slug": "cike", "en": "NOW",
           "desc": "国际、社会、公共政策、气候。克制，只陈述可核实的事实。",
           "cta": "世界发生了什么，我们慢慢说清楚。"},
    "LGC": {"name": "冷观察", "slug": "lengguancha", "en": "COLD READ",
            "desc": "一个数字、一张图背后的逻辑。短、锐、留话口。",
            "cta": "每天一个数字，看懂它背后的逻辑。"},
}
COL_ORDER = ["CZD", "QY", "CK", "LGC"]

TOPICS = {
    "ai": ("AI", "大模型、智能体与它改变的工作"),
    "chip": ("芯片", "半导体、算力与供应链"),
    "space": ("航天", "火箭、卫星与轨道上的生意"),
    "medtech": ("医疗器械", "器械、影像、手术机器人与监管"),
    "bio": ("生物医药", "新药、临床与底层生物技术"),
    "material": ("新材料", "材料、能源与制造工艺"),
    "finance": ("财经", "市场、政策与钱的方向"),
    "world": ("国际", "世界在发生什么"),
    "health": ("公共卫生", "疾病、疫苗与医疗体系"),
    "climate": ("气候", "气候、环境与能源转型"),
}
TOPIC_ORDER = ["ai", "chip", "space", "medtech", "bio", "material", "finance", "world", "health", "climate"]
FOCUS = ["ai", "chip", "space", "medtech"]

WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
WEEKDAYS_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def rfc822(iso: str) -> str:
    dt = datetime.strptime(iso[:16], "%Y-%m-%dT%H:%M")
    return f"{WEEKDAYS_EN[dt.weekday()]}, {dt.day:02d} {MONTHS_EN[dt.month - 1]} {dt.year} {dt:%H:%M:%S} +0800"


# ---------------------------------------------------------------- 小工具
def e(s: str) -> str:
    return html.escape(str(s or ""), quote=True)


def fmt_date(d: str) -> str:
    dt = datetime.strptime(d, "%Y-%m-%d")
    return f"{dt.year} 年 {dt.month} 月 {dt.day} 日"


def fmt_md(d: str) -> str:
    dt = datetime.strptime(d, "%Y-%m-%d")
    return f"{dt.month} 月 {dt.day} 日"


def weekday(d: str) -> str:
    return WEEKDAYS[datetime.strptime(d, "%Y-%m-%d").weekday()]


def hhmm(iso: str | None) -> str:
    if not iso:
        return ""
    m = re.search(r"T(\d{2}:\d{2})", iso)
    return m.group(1) if m else ""


def read_time(p: dict) -> int:
    n = len(p.get("lead", "")) + sum(len(x) for x in p.get("body", [])) + len(p.get("takeaway", ""))
    return max(2, round(n / 380))


def clean(s: str) -> str:
    """去掉 RSS 残留的 HTML 实体与不可见字符。"""
    s = html.unescape(str(s or "")).replace("\xa0", " ").replace("\u200b", "")
    return re.sub(r"\s+", " ", s).strip()


def clean_tag(t: str) -> str:
    return t.lstrip("#")


def cover_of(p: dict) -> dict | None:
    for im in p.get("images", []):
        if im.get("role") == "cover":
            return im
    return (p.get("images") or [None])[0]


def takeaway_text(p: dict) -> str:
    return re.sub(r"^关你什么事\s*[：:]\s*", "", p.get("takeaway", ""))


def post_url(p: dict) -> str:
    return f"post/{p['id']}.html"


def load_headlines() -> dict:
    """站点标题与小红书标题分开：站点用简洁、点明要点的 headline。"""
    f = ROOT / "data" / "headlines.json"
    if not f.exists():
        return {}
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if not k.startswith("_")}
    except Exception as exc:
        print(f"  ! headlines.json 读取失败: {exc}")
        return {}


HEADLINES = load_headlines()


def headline(p: dict) -> str:
    t = HEADLINES.get(p["id"]) or p.get("headline") or p["title"]
    # 数字+单位粘成一个整体，避免主标题断成「25 / 万美元」（靠标题字号配平）
    t = re.sub(r"(?<=\d)(?=[万亿])", "\u2060", t)
    return re.sub(r"(?<=[万亿])(?=美元|元)", "\u2060", t)


def col_url(c: str) -> str:
    return f"column/{COLUMNS[c]['slug']}.html"


def topic_url(t: str) -> str:
    return f"topic/{t}.html"


def day_url(d: str) -> str:
    y, m, dd = d.split("-")
    return f"{y}/{m}/{dd}/index.html"


# ---------------------------------------------------------------- 载入
def load_posts() -> list[dict]:
    items = []
    for p in sorted((ROOT / "data" / "posts").glob("*/*.json")):
        try:
            items.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception as exc:
            print(f"  ! 跳过 {p.name}: {exc}")
    items.sort(key=lambda x: (x.get("date", ""), x.get("published_at", ""), x.get("slot", "")), reverse=True)
    return items


def load_briefs() -> list[dict]:
    seen, items = set(), []
    for f in sorted((ROOT / "data" / "briefs").glob("*.json"), reverse=True):
        try:
            for b in json.loads(f.read_text(encoding="utf-8")):
                if b["id"] in seen:
                    continue
                seen.add(b["id"])
                items.append(b)
        except Exception as exc:
            print(f"  ! 跳过 {f.name}: {exc}")
    items.sort(key=lambda x: (x.get("published") or x.get("collected_at") or ""), reverse=True)
    return items


# ---------------------------------------------------------------- 骨架
def nav(root: str, active: str = "") -> str:
    links = [("首页", f"{root}index.html", "home")]
    links += [(COLUMNS[c]["name"], f"{root}{col_url(c)}", c) for c in COL_ORDER]
    out = "".join(
        f'<a class="{"on" if key == active else ""}" href="{u}">{label}</a>'
        for label, u, key in links
    )
    focus = "".join(
        f'<a href="{root}{topic_url(t)}">{TOPICS[t][0]}</a>' for t in FOCUS
    )
    return f'''<nav class="nav"><div class="nav-in">
{out}<span class="sep"></span><span class="label">领域</span>{focus}
<span class="grow"></span>
<a href="{root}archive/index.html">归档</a>
<a href="{root}about.html">关于</a>
<button class="search-btn" data-search>搜索</button>
</div></nav>'''


def header(root: str, active: str, issue: int, today: str, page_date: str | None = None) -> str:
    pd = page_date or today
    return f'''<header class="masthead wrap">
  <div class="mast-top">
    <span>第 {issue:03d} 期 <span class="dot">·</span> 每日新闻纸</span>
    <div class="cal-wrap">
      <button class="cal-btn" data-cal data-date="{pd}" aria-expanded="false" aria-controls="cal-pop">
        <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><path d="M2.5 4.5h11v9h-11zM2.5 7.5h11M5.5 2.5v4M10.5 2.5v4" fill="none" stroke="currentColor" stroke-width="1.2"/></svg>
        <span>{pd.replace("-", ".")}</span><span class="cal-wd">{weekday(pd)}</span>
      </button>
      <div class="cal-pop" id="cal-pop" hidden></div>
    </div>
  </div>
  <div class="mast-name"><a href="{root}index.html">{SITE["name"]}</a></div>
  <div class="mast-motto">{SITE["tagline"]}</div>
  <div class="rule-double"></div>
</header>
{nav(root, active)}'''


def footer(root: str) -> str:
    cols = "".join(
        f'<a href="{root}{col_url(c)}">{COLUMNS[c]["name"]}</a><br>' for c in COL_ORDER
    )
    topics = "".join(
        f'<a href="{root}{topic_url(t)}">{TOPICS[t][0]}</a> · ' for t in FOCUS
    ).rstrip(" ·")
    return f'''<footer class="foot"><div class="wrap foot-in">
  <div>
    <div class="brand">{SITE["name"]}</div>
    <p>{SITE["desc"]}</p>
    <p style="margin-top:10px;color:var(--dim)">同步更新于小红书 · 每日 5–6 条深读 + 数十条快讯</p>
  </div>
  <div><h4>栏目</h4><p>{cols}</p></div>
  <div><h4>重点领域</h4><p>{topics}</p>
    <p style="margin-top:10px"><a href="{root}feed.xml">RSS 订阅</a> · <a href="{root}archive/index.html">全部归档</a></p></div>
  <div class="legal">
    本站为个人观察与解读。新闻事实与图片版权归原出处，摘要仅用于评论与索引，点击可回到原文。
    发现事实错误或版权问题，请在原文评论区留言，我会更正或删除。 · 第 01 版 · 责任编辑 驿路 · {SITE["name"]} · 2026
  </div>
</div></footer>'''


def shell(root: str, title: str, body: str, active: str, issue: int, today: str, desc: str = "",
          og_img: str = "", page_date: str | None = None) -> str:
    desc = desc or SITE["desc"]
    og = f'<meta property="og:image" content="{e(og_img)}">' if og_img else ""
    return f'''<!doctype html><html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{e(SITE["name"])}">
{og}
<link rel="alternate" type="application/rss+xml" title="{e(SITE["name"])}" href="{root}feed.xml">
<link rel="icon" href="{root}favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{root}style.css">
<script>window.__ROOT__="{root}";</script>
</head><body>
{header(root, active, issue, today, page_date)}
<div class="page-main">
{body}
</div>
{footer(root)}
<script src="{root}app.js" defer></script>
</body></html>'''


# ---------------------------------------------------------------- 组件
def kicker(p: dict) -> str:
    c = COLUMNS[p["column"]]
    return f'<div class="kicker">{c["name"]}<span class="no">No.{p["issue"]:03d}</span></div>'


def card(root: str, p: dict, with_img: bool = True) -> str:
    c = COLUMNS[p["column"]]
    cov = cover_of(p)
    img = ""
    if with_img and cov:
        img = f'<div class="card-thumb"><img src="{root}{cov["file"]}" alt="" loading="lazy"></div>'
    cls = "card" if img else "card noimg"
    return f'''<a class="{cls}" href="{root}{post_url(p)}">
  {img}
  <div class="card-body">
    <div class="card-kicker">{c["name"]} · No.{p["issue"]:03d}</div>
    <h3>{e(headline(p))}</h3>
    <p>{e(p["lead"])}</p>
    <div class="meta">{fmt_md(p["date"])} · {read_time(p)} 分钟</div>
  </div>
</a>'''


def brief_row(root: str, b: dict, show_sum: bool = False) -> str:
    t = hhmm(b.get("published"))
    topics = " ".join(TOPICS[x][0] for x in b.get("topics", []) if x in TOPICS)
    summ = f'<span class="sum">{e(clean(b.get("summary", "")))}</span>' if show_sum and b.get("summary") else ""
    return f'''<li class="brief"><time>{t or "—"}</time>
  <div><a href="{b["url"]}" target="_blank" rel="noopener">{e(clean(b["title"]))}</a><span class="src">{e(clean(b["source"]))} · {e(topics)}</span>{summ}</div>
</li>'''


def lead_block(root: str, p: dict, others: list[dict] | None = None) -> str:
    c = COLUMNS[p["column"]]
    cov = cover_of(p)
    media = f'<a class="lead-media" href="{root}{post_url(p)}"><img src="{root}{cov["file"]}" alt="{e(headline(p))}"></a>' if cov else ""
    tk = takeaway_text(p)
    tk_html = f'<p class="lead-take"><span>关你什么事</span>{e(tk)}</p>' if tk else ""
    picks = [x for x in (others or []) if x["id"] != p["id"]][:3]
    idx_html = ""
    if picks:
        items = "".join(
            f'<li><a href="{root}{post_url(x)}">{e(headline(x))}</a><em>{COLUMNS[x["column"]]["name"]}</em></li>'
            for x in picks
        )
        idx_html = f'<div class="lead-index"><span class="lab">本期要目</span><ol>{items}</ol></div>'
    return f'''<section class="lead">
  {media}
  <div class="lead-body">
    <div class="kicker">{c["name"]}<span class="no">No.{p["issue"]:03d} · {fmt_md(p["date"])}</span></div>
    <h1><a href="{root}{post_url(p)}">{e(headline(p))}</a></h1>
    <p class="dek">{e(p["lead"])}</p>
    {tk_html}
    {idx_html}
    <div class="meta">{read_time(p)} 分钟阅读 · {len(p.get("sources", []))} 个信源</div>
    <a class="readmore" href="{root}{post_url(p)}">读全文 <span>→</span></a>
  </div>
</section>'''


def sec_head(title: str, more: str = "", more_url: str = "") -> str:
    tail = f'<a class="more" href="{more_url}">{more} →</a>' if more else ""
    return f'<div class="sec-head"><h2>{title}</h2>{tail}</div>'


# ---------------------------------------------------------------- 页面
def build_index(posts: list[dict], briefs: list[dict], today: str, issue: int) -> str:
    root = ""
    lead = lead_block(root, posts[0], posts[1:]) if posts else ""
    rest = posts[1:7]
    cards = "".join(card(root, p) for p in rest)
    card_sec = sec_head("今日其余", "全部归档", "archive/index.html") + f'<div class="cards">{cards}</div>' if rest else ""

    deep_today = [p for p in posts if p["date"] == today]
    brief_today = [b for b in briefs if b["date"] == today] or briefs[:16]
    brief_items = "".join(brief_row(root, b) for b in brief_today[:14])
    more_brief = f'<a class="more" href="{root}briefs.html">全部 {len(briefs)} 条 →</a>'

    topic_rows = ""
    for t in TOPIC_ORDER:
        n = sum(1 for p in posts if t in p.get("topics", [])) + sum(1 for b in briefs if t in b.get("topics", []))
        topic_rows += f'''<a class="topic-row" href="{root}{topic_url(t)}">
  <span><i class="bar" style="background:var(--acc);opacity:{'.9' if t in FOCUS else '.35'}"></i>{TOPICS[t][0]}</span>
  <span class="count">{n:02d}</span></a>'''

    days = sorted({p["date"] for p in posts}, reverse=True)[:8]
    day_rows = "".join(
        f'<a class="topic-row" href="{root}{day_url(d)}"><span>{fmt_md(d)} · {weekday(d)}</span>'
        f'<span class="count">{sum(1 for p in posts if p["date"] == d):02d}</span></a>'
        for d in days
    )

    body = f'''<div class="wrap">
<div class="ticker">
  <span><b class="tk-tag">快讯</b><i class="live"></i>今日 <b>{len(deep_today)}</b> 条深读 · <b>{len(brief_today)}</b> 条快讯</span>
  <span>最近更新 {hhmm(posts[0]["published_at"]) if posts else "—"} · 北京时间</span>
</div>
<section class="report-art">
  <picture><source media="(max-width:820px)" srcset="hero-forward-small.jpg"><img src="hero-forward.jpg" alt="本报题图：工业与人群木刻" loading="lazy"></picture>
  <div class="art-cap"><span>本报题图</span><span>木刻 · 版画</span></div>
</section>
{lead}
{card_sec}
<div class="home-grid" style="margin-top:46px">
  <div>
    {sec_head("快讯", "全部快讯", "briefs.html")}
    <ul class="briefs">{brief_items}</ul>
    <p style="margin-top:18px">{more_brief}</p>
  </div>
  <aside class="rail">
    <div class="panel"><h3>领域</h3><div class="topic-list">{topic_rows}</div></div>
    <div class="panel"><h3>最近几天</h3><div class="topic-list">{day_rows}</div></div>
    <div class="panel"><h3>关于</h3>
      <p style="font-size:13px;color:var(--dim);line-height:1.9">{SITE["desc"]}<br><br>
      每条都回答三件事：发生了什么、为什么重要、关你什么事。</p>
    </div>
  </aside>
</div>
</div>'''
    return shell(root, f'{SITE["name"]} · {fmt_date(today)}', body, "home", issue, today)


def build_post(p: dict, posts: list[dict], issue: int, today: str) -> str:
    root = "../"
    c = COLUMNS[p["column"]]
    cov = cover_of(p)
    others = [im for im in p.get("images", []) if im is not cov]
    gallery = ""
    if others:
        figs = ""
        for im in others:
            label = "信息图" if im.get("role") == "data" else ("对比图" if im.get("role") == "split" else "配图")
            figs += f'<figure><img src="{root}{im["file"]}" alt="" loading="lazy"><figcaption>{label} · {im.get("credit", "自制")}</figcaption></figure>'
        gallery = f'<div class="gallery">{figs}</div>'

    paras = "".join(f"<p>{e(x)}</p>" for x in p.get("body", []))
    tk = takeaway_text(p)
    tk_block = f'<div class="takeaway"><span class="lab">关你什么事</span><p>{e(tk)}</p></div>' if tk else ""
    q = p.get("question")
    q_block = f'<div class="question"><span class="lab">留个话口</span>{e(q)}</div>' if q else ""

    srcs = p.get("sources", [])

    def _src(s):
        label = f'{e(s["name"])}（{e(s["date"])}）' if s.get("date") else e(s["name"])
        if s.get("url"):
            return f'<a href="{e(s["url"])}" target="_blank" rel="noopener">{label}</a>'
        return label

    src_html = "、".join(_src(s) for s in srcs) or "见正文"
    tags = " ".join(f'<a href="{root}{topic_url(t)}">{TOPICS[t][0]}</a>' for t in p.get("topics", []) if t in TOPICS)

    same = [x for x in posts if x["column"] == p["column"] and x["id"] != p["id"]]
    older = [x for x in same if x["published_at"] < p["published_at"]]
    newer = [x for x in same if x["published_at"] > p["published_at"]]
    prev_p = older[0] if older else None
    next_p = newer[0] if newer else None
    nav_links = ""
    if prev_p:
        nav_links += f'<a href="{root}{post_url(prev_p)}"><span class="dir">上一篇</span>{e(headline(prev_p))}</a>'
    else:
        nav_links += "<span></span>"
    if next_p:
        nav_links += f'<a href="{root}{post_url(next_p)}" style="text-align:right"><span class="dir">下一篇</span>{e(headline(next_p))}</a>'

    hero = f'<figure class="hero"><img src="{root}{cov["file"]}" alt="{e(headline(p))}"><figcaption>封面 · {cov.get("credit", "自制")}</figcaption></figure>' if cov else ""

    body = f'''<div class="wrap">
<article class="post">
  <header class="post-head">
    <div class="kicker"><a href="{root}{col_url(p["column"])}">{c["name"]}</a><span class="no">No.{p["issue"]:03d}</span></div>
    <h1>{e(headline(p))}</h1>
    <p class="dek">{e(p["lead"])}</p>
    <div class="byline"><span>{fmt_date(p["date"])} {hhmm(p["published_at"])}</span>
      <span>{read_time(p)} 分钟阅读</span><span class="tagline">{tags}</span></div>
  </header>
  {hero}
  <div class="prose">{paras}</div>
  {tk_block}
  {q_block}
  {gallery}
  <div class="sources"><b>来源</b>{src_html}</div>
  <div class="end-mark"><span>本期完</span><i class="seal-char" aria-hidden="true">驿</i></div>
  <div class="post-nav">{nav_links}</div>
</article>
</div>'''
    desc = p["lead"][:80]
    og_img = f'{SITE["base"].rstrip("/")}/{cov["file"]}' if cov else ""
    return shell(root, f'{headline(p)} · {SITE["name"]}', body, p["column"], issue, today, desc, og_img, page_date=p["date"])


def build_column(c: str, posts: list[dict], issue: int, today: str) -> str:
    root = "../"
    meta = COLUMNS[c]
    items = [p for p in posts if p["column"] == c]
    cards = "".join(card(root, p) for p in items) or '<p style="color:var(--dim)">这个栏目还在积累。</p>'
    body = f'''<div class="wrap">
<div class="page-head">
  <div><h1>{meta["name"]}</h1><p class="desc" style="margin-top:14px">{meta["desc"]}</p></div>
  <div class="count">{len(items)} 篇 · {meta["en"]}</div>
</div>
<div class="cards">{cards}</div>
</div>'''
    return shell(root, f'{meta["name"]} · {SITE["name"]}', body, c, issue, today)


def build_topic(t: str, posts: list[dict], briefs: list[dict], issue: int, today: str) -> str:
    root = "../"
    name, desc = TOPICS[t]
    dps = [p for p in posts if t in p.get("topics", [])]
    bs = [b for b in briefs if t in b.get("topics", [])]
    cards = "".join(card(root, p) for p in dps)
    deep_sec = sec_head(f"{name} · 深读") + f'<div class="cards">{cards}</div>' if dps else ""
    briefs_html = "".join(brief_row(root, b, True) for b in bs[:30])
    brief_sec = sec_head(f"{name} · 快讯") + f'<ul class="briefs wide">{briefs_html}</ul>' if bs else ""
    empty = '<p style="color:var(--dim);padding:20px 0">这个领域还在积累，等第一条。</p>' if not (dps or bs) else ""
    body = f'''<div class="wrap">
<div class="page-head">
  <div><h1>{name}</h1><p class="desc" style="margin-top:14px">{desc}</p></div>
  <div class="count">{len(dps)} 篇深读 · {len(bs)} 条快讯</div>
</div>
{deep_sec}{brief_sec}{empty}
</div>'''
    return shell(root, f'{name} · {SITE["name"]}', body, t, issue, today)


def build_day(d: str, posts: list[dict], briefs: list[dict], issue: int, today: str) -> str:
    root = "../../../"
    dps = [p for p in posts if p["date"] == d]
    bs = [b for b in briefs if b["date"] == d]
    cards = "".join(card(root, p) for p in dps)
    briefs_html = "".join(brief_row(root, b, True) for b in bs)
    body = f'''<div class="wrap">
<div class="page-head">
  <div><h1>{fmt_date(d)}</h1><p class="desc" style="margin-top:12px">{weekday(d)} · 当天全部内容</p></div>
  <div class="count">{len(dps)} 篇深读 · {len(bs)} 条快讯</div>
</div>
{sec_head("深读")}<div class="cards">{cards}</div>
{sec_head("快讯")}<ul class="briefs wide">{briefs_html}</ul>
<p style="margin-top:24px"><a class="more" href="{root}archive/index.html">← 全部归档</a></p>
</div>'''
    return shell(root, f'{fmt_date(d)} · {SITE["name"]}', body, "", issue, today, page_date=d)


def build_archive(posts: list[dict], issue: int, today: str) -> str:
    root = "../"
    groups: dict[str, list[str]] = {}
    for p in posts:
        groups.setdefault(p["date"][:7], []).append(p["date"])
    html_groups = ""
    for ym in sorted(groups, reverse=True):
        rows = ""
        for d in sorted(set(groups[ym]), reverse=True):
            n = sum(1 for p in posts if p["date"] == d)
            rows += f'<div class="archive-row"><time>{d}</time><a href="{root}{day_url(d)}">{fmt_date(d)} · {weekday(d)}</a><span class="n">{n} 篇</span></div>'
        html_groups += f'<div class="archive-group"><h3>{ym.replace("-", " / ")}</h3>{rows}</div>'
    body = f'''<div class="wrap">
<div class="page-head"><div><h1>归档</h1><p class="desc" style="margin-top:14px">按日期回看，一天都没丢。</p></div>
<div class="count">{len(posts)} 篇 · {len(groups)} 个月</div></div>
{html_groups}
</div>'''
    return shell(root, f'归档 · {SITE["name"]}', body, "", issue, today)


def build_briefs(briefs: list[dict], issue: int, today: str) -> str:
    root = ""
    by_day: dict[str, list[dict]] = {}
    for b in briefs:
        by_day.setdefault(b["date"], []).append(b)
    sections = ""
    for d in sorted(by_day, reverse=True)[:20]:
        rows = "".join(brief_row(root, b, True) for b in by_day[d])
        sections += f'{sec_head(fmt_md(d) + " · " + weekday(d))}<ul class="briefs wide">{rows}</ul>'
    chips = "".join(
        f'<a class="chip" href="{topic_url(t)}">{TOPICS[t][0]} {sum(1 for b in briefs if t in b.get("topics", []))}</a>'
        for t in TOPIC_ORDER if any(t in b.get("topics", []) for b in briefs)
    )
    body = f'''<div class="wrap">
<div class="page-head"><div><h1>快讯</h1><p class="desc" style="margin-top:14px">只存标题、一句摘要和原文链接。判断留在深读里。</p></div>
<div class="count">{len(briefs)} 条 · {len(by_day)} 天</div></div>
<div class="chips"><a class="chip" href="{root}briefs.html">全部 {len(briefs)}</a>{chips}</div>
{sections}
</div>'''
    return shell(root, f'快讯 · {SITE["name"]}', body, "", issue, today)


def build_about(issue: int, today: str) -> str:
    root = ""
    body = f'''<div class="wrap">
<div class="page-head"><div><h1>关于</h1></div><div class="count">EST. 2026 · 每日更新</div></div>
<div class="prose" style="margin-top:0">
<p>这是一个人的新闻观察站。每天从公开信源里挑几条真正重要的新闻，把事实、机制和“关我什么事”分开写清楚。</p>
<p>我判断一条新闻值不值得写，只用三个问题：发生了什么？为什么会这样？跟普通人有什么关系？三个都答不上来，就不写。</p>
<p>内容分四栏：财知道（政策与市场）、前沿（AI、芯片、航天、生物、新材料）、此刻（国际与社会）、冷观察（一个数字背后的逻辑）。重点领域另有入口：AI、芯片、航天、医疗器械。</p>
<p>信源以官方公告、权威媒体和机构报告为主，通常交叉两家以上；时间、数字、单位都写清楚，传闻标注“尚未证实”。不荐股、不预测涨跌、不做政治评论。</p>
<p>版权：本站的文字是自己的解读；新闻事实与图片版权归原出处，快讯只保留标题、一句摘要和原文链接，点击可回原文。若原出处认为有不妥，请联系删除，我会在第一时间处理。</p>
<p>更新节奏：每天 5–6 条深读，快讯随抓随更新。也可以从 <a href="{root}feed.xml" style="border-bottom:1px solid var(--ink)">RSS</a> 订阅。</p>
</div></div>'''
    return shell(root, f'关于 · {SITE["name"]}', body, "", issue, today)


# ---------------------------------------------------------------- 订阅 / 索引
def build_feed(posts: list[dict], today: str) -> str:
    items = ""
    for p in posts[:40]:
        link = f'{SITE["base"].rstrip("/")}/{post_url(p)}'
        items += f'''<item><title>{e(headline(p))}</title><link>{e(link)}</link>
<guid isPermaLink="true">{e(link)}</guid><pubDate>{rfc822(p["published_at"])}</pubDate>
<description>{e(p["lead"])}</description></item>'''
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>{e(SITE["name"])}</title>
<link>{e(SITE["base"])}</link><description>{e(SITE["desc"])}</description>
<language>zh-CN</language><lastBuildDate>{rfc822(today + "T23:59")}</lastBuildDate>
{items}</channel></rss>'''


def build_search_index(posts: list[dict], briefs: list[dict]) -> str:
    rows = []
    for p in posts:
        rows.append({"t": headline(p).replace("\u2060", ""), "u": post_url(p), "c": f'{COLUMNS[p["column"]]["name"]} · No.{p["issue"]:03d}',
                     "d": p["date"], "g": " ".join(clean_tag(t) for t in p.get("tags", [])) + " " + " ".join(TOPICS[t][0] for t in p.get("topics", []) if t in TOPICS)})
    for b in briefs:
        rows.append({"t": clean(b["title"]), "u": b["url"], "c": clean(b["source"]), "d": b["date"],
                     "g": " ".join(TOPICS[t][0] for t in b.get("topics", []) if t in TOPICS)})
    return json.dumps(rows, ensure_ascii=False, separators=(",", ":"))


def build_calendar(posts: list[dict]) -> str:
    dates: dict[str, int] = {}
    for p in posts:
        dates[p["date"]] = dates.get(p["date"], 0) + 1
    return json.dumps({"dates": dates, "latest": posts[0]["date"]}, ensure_ascii=False, separators=(",", ":"))


def build_sitemap(posts: list[dict], today: str) -> str:
    urls = [f'{SITE["base"]}/index.html', f'{SITE["base"]}/archive/index.html', f'{SITE["base"]}/briefs.html']
    urls += [f'{SITE["base"]}/{post_url(p)}' for p in posts]
    urls += [f'{SITE["base"]}/{col_url(c)}' for c in COL_ORDER]
    urls += [f'{SITE["base"]}/{topic_url(t)}' for t in TOPIC_ORDER]
    body = "".join(f"<url><loc>{e(u)}</loc><lastmod>{today}</lastmod></url>" for u in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>'


# ---------------------------------------------------------------- 主流程
def write(rel: str, content: str) -> None:
    p = DIST / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def main() -> None:
    posts, briefs = load_posts(), load_briefs()
    if not posts:
        print("没有稿件，先跑 sync_posts.py")
        return

    today = posts[0]["date"]
    issue = len({p["date"] for p in posts})

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    for name in ("style.css", "app.js", "favicon.svg", "paper.jpg", "halftone.png", "seal.png", "stamp-touban.png", "hero-forward.jpg", "hero-forward-small.jpg"):
        shutil.copyfile(ROOT / "static" / name, DIST / name)
    if (ROOT / "assets").exists():
        shutil.copytree(ROOT / "assets", DIST / "assets")

    write("index.html", build_index(posts, briefs, today, issue))
    write("briefs.html", build_briefs(briefs, issue, today))
    write("archive/index.html", build_archive(posts, issue, today))
    write("about.html", build_about(issue, today))
    write("feed.xml", build_feed(posts, today))
    write("search.json", build_search_index(posts, briefs))
    write("calendar.json", build_calendar(posts))
    write("sitemap.xml", build_sitemap(posts, today))
    write("robots.txt", f'User-agent: *\nAllow: /\nSitemap: {SITE["base"]}/sitemap.xml\n')

    for p in posts:
        write(post_url(p), build_post(p, posts, issue, today))
    for c in COL_ORDER:
        write(col_url(c), build_column(c, posts, issue, today))
    for t in TOPIC_ORDER:
        write(topic_url(t), build_topic(t, posts, briefs, issue, today))
    for d in sorted({p["date"] for p in posts}):
        write(day_url(d), build_day(d, posts, briefs, issue, today))

    size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file()) / 1024 / 1024
    print(f"构建完成：{len(posts)} 篇深读 · {len(briefs)} 条快讯 · {issue} 个日期")
    print(f"输出 {DIST}  ({size:.1f} MB)")
    print("本地预览： python serve.py  ->  http://127.0.0.1:8765")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
