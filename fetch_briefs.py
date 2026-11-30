# -*- coding: utf-8 -*-
"""抓 RSS 快讯（只存标题 + 一句摘要 + 原文链接，不转载正文）。

输出 data/briefs/<date>.json；同一天重复运行会合并去重。
用法： python fetch_briefs.py [--limit 60]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent

FEEDS = [
    {"name": "量子位", "url": "https://www.qbitai.com/feed", "topics": ["ai"], "cap": 5},
    {"name": "极客公园", "url": "https://www.geekpark.net/rss", "topics": [], "cap": 5, "filter": True},
    {"name": "爱范儿", "url": "https://www.ifanr.com/feed", "topics": [], "cap": 4, "filter": True},
    {"name": "钛媒体", "url": "https://www.tmtpost.com/rss", "topics": [], "cap": 4, "filter": True},
    {"name": "科学网", "url": "https://www.sciencenet.cn/xml/rss.aspx?type=news", "topics": [], "cap": 5, "filter": True},
    {"name": "SpaceNews", "url": "https://spacenews.com/feed/", "topics": ["space"], "cap": 4, "lang": "en"},
    {"name": "IT之家", "url": "https://www.ithome.com/rss/", "topics": [], "cap": 6, "filter": True},
    {"name": "中新·健康", "url": "https://www.chinanews.com.cn/rss/health.xml", "topics": ["health", "medtech"], "cap": 5},
    {"name": "中新·财经", "url": "https://www.chinanews.com.cn/rss/finance.xml", "topics": ["finance"], "cap": 4},
    {"name": "中新·国际", "url": "https://www.chinanews.com.cn/rss/world.xml", "topics": ["world"], "cap": 4},
]

TOPIC_WORDS = {
    "ai": ["AI", "人工智能", "大模型", "OpenAI", "Anthropic", "智能体", "算法", "模型", "Agent"],
    "chip": ["芯片", "半导体", "晶圆", "GPU", "光刻", "存储", "HBM", "制程", "英伟达", "算力"],
    "space": ["航天", "火箭", "卫星", "空间站", "探月", "火星", "发射", "轨道", "NASA", "SpaceX", "launch", "satellite", "lunar"],
    "medtech": ["医疗器械", "手术机器人", "影像设备", "体外诊断", "IVD", "植入", "耗材", "械企", "药监", "医疗"],
    "bio": ["生物", "医药", "新药", "临床", "疫苗", "基因", "细胞", "抗体", "试验", "FDA"],
    "material": ["材料", "石墨烯", "超导", "合金", "电池", "光伏", "钙钛矿"],
    "finance": ["证券", "股票", "A股", "券商", "基金", "利率", "融资", "退市", "市值", "财报", "银行", "央行", "债", "评级"],
    "world": ["美国", "欧洲", "法国", "德国", "日本", "英国", "俄罗斯", "乌克兰", "联合国", "关税"],
    "climate": ["气候", "碳排放", "新能源", "风电", "气温", "环保"],
    "health": ["麻疹", "疫情", "病毒", "公共卫生", "WHO", "疾控", "医院"],
}

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def strip_html(s: str) -> str:
    s = re.sub(r"<script.*?</script>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", unescape(s)).strip()


def norm(t: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff]+", "", t).lower()


def classify(text: str, defaults: list[str]) -> list[str]:
    scores = []
    for topic, words in TOPIC_WORDS.items():
        score = sum(text.count(w) for w in words)
        if score:
            scores.append((score, topic))
    scores.sort(reverse=True)
    picked = [t for _, t in scores[:2]]
    return picked or defaults or ["world"]


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def parse_feed(raw: bytes) -> list[dict]:
    text = raw.decode("utf-8", errors="replace")
    text = re.sub(r"^\s*<\?xml[^>]*\?>", "", text).strip()
    # 修掉裸 & 和未声明实体（不少国内 RSS 这里就是坏的）
    text = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", text)

    root = None
    try:
        from lxml import etree  # type: ignore

        parser = etree.XMLParser(recover=True, huge_tree=True, resolve_entities=False)
        root = etree.fromstring(text.encode("utf-8"), parser=parser)
    except Exception:
        try:
            root = ET.fromstring(text)
        except Exception:
            return []
    if root is None:
        return []

    items = []
    for it in root.iter("item"):
        title = strip_html(it.findtext("title") or "")
        link = (it.findtext("link") or "").strip()
        desc = strip_html(it.findtext("description") or "")
        date = it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date") or ""
        if title and link:
            items.append({"title": title, "url": link, "summary": desc, "date": date})

    A = "{http://www.w3.org/2005/Atom}"
    for it in root.iter(A + "entry"):
        title = strip_html(it.findtext(A + "title") or "")
        link_el = it.find(A + "link")
        link = link_el.get("href") if link_el is not None else ""
        desc = strip_html(it.findtext(A + "summary") or it.findtext(A + "content") or "")
        date = it.findtext(A + "updated") or it.findtext(A + "published") or ""
        if title and link:
            items.append({"title": title, "url": link, "summary": desc, "date": date})

    R = "{http://purl.org/rss/1.0/}"
    for it in root.iter(R + "item"):
        title = strip_html(it.findtext(R + "title") or "")
        link = (it.findtext(R + "link") or "").strip()
        desc = strip_html(it.findtext(R + "description") or "")
        date = it.findtext("{http://purl.org/dc/elements/1.1/}date") or ""
        if title and link:
            items.append({"title": title, "url": link, "summary": desc, "date": date})

    return items


def to_iso(s: str) -> str | None:
    if not s:
        return None
    try:
        dt = parsedate_to_datetime(s)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        pass
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}T{m.group(4)}:{m.group(5)}:00+08:00"
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=60, help="当天最多保留多少条")
    args = ap.parse_args()

    today = datetime.now().strftime("%Y-%m-%d")
    out_path = ROOT / "data" / "briefs" / f"{today}.json"
    existing: list[dict] = []
    if out_path.exists():
        existing = json.loads(out_path.read_text(encoding="utf-8"))
    seen = {norm(b["title"]) for b in existing}
    seen_urls = {b["url"] for b in existing}

    # 已发深读的标题也算重复
    for p in (ROOT / "data" / "posts").rglob("*.json"):
        try:
            seen.add(norm(json.loads(p.read_text(encoding="utf-8"))["title"]))
        except Exception:
            pass

    fresh = []
    for feed in FEEDS:
        try:
            items = parse_feed(fetch(feed["url"]))
        except Exception as e:
            print(f"  ! {feed['name']}: {e}")
            continue
        kept = 0
        for it in items:
            if kept >= feed["cap"]:
                break
            title = it["title"].strip()
            n = norm(title)
            if not n or n in seen or it["url"] in seen_urls:
                continue
            if len(title) < 6:
                continue
            blob = title + " " + it["summary"][:200]
            if feed.get("filter") and not any(w in blob for words in TOPIC_WORDS.values() for w in words):
                continue
            summary = it["summary"]
            if summary and len(summary) > 72:
                summary = summary[:72].rstrip() + "…"
            fresh.append({
                "id": "b" + hashlib.md5(it["url"].encode()).hexdigest()[:12],
                "date": today,
                "title": title,
                "url": it["url"],
                "source": feed["name"],
                "published": to_iso(it["date"]),
                "summary": summary,
                "topics": classify(blob, feed["topics"]),
                "lang": feed.get("lang", "zh"),
                "collected_at": datetime.now().isoformat(timespec="seconds"),
            })
            seen.add(n)
            seen_urls.add(it["url"])
            kept += 1
        print(f"  · {feed['name']}: +{kept}")

    merged = fresh + existing
    merged.sort(key=lambda b: b.get("published") or b["collected_at"], reverse=True)
    merged = merged[: args.limit]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n"
    )
    print(f"\n快讯 {today}: {len(fresh)} 新增 / {len(merged)} 总计 -> {out_path}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
