# -*- coding: utf-8 -*-
"""把看世界号已发布的稿件同步成站点的结构化数据（一条新闻一个 JSON）。

数据源（只读，不改动）：
  D:\\小红书ai专栏\\看世界号\\<date>\\<HHMM>-<col>.txt      稿件正文
  D:\\小红书ai专栏\\_底座\\发布记录.csv                     标题 / 发布时间
  D:\\小红书ai专栏\\看世界号\\<date>\\<HHMM>-<col>-*.png     三张配图

输出：
  data/posts/<date>/<slug>.json
  assets/img/<date>/<slug>-poster.png|data.png|split.png

用法： python sync_posts.py            # 全量同步（幂等，已有文件会覆盖）
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = Path(r"D:\小红书ai专栏\看世界号")
LOG = Path(r"D:\小红书ai专栏\_底座\发布记录.csv")

COLUMNS = {"财知道": "CZD", "前沿": "QY", "此刻": "CK", "冷观察": "LGC"}
COL_BY_SUFFIX = {"czd": "CZD", "qy": "QY", "ck": "CK", "lgc": "LGC"}

# 早期稿件没有【栏目】头（首条深夜发布），按文件名补
OVERRIDES = {"0800-czd": {"column": "CZD", "issue": 1}}

# 领域分类：栏目管“怎么写”，topics 管“写什么”
TOPIC_RULES = {
    "ai": ["AI", "人工智能", "大模型", "OpenAI", "Anthropic", "模型", "算法", "智能体", "agent"],
    "chip": ["芯片", "半导体", "晶圆", "GPU", "显卡", "光刻", "存储", "HBM", "制程", "英伟达"],
    "space": ["航天", "火箭", "卫星", "空间站", "探月", "火星", "发射", "轨道"],
    "medtech": ["医疗器械", "手术机器人", "影像设备", "体外诊断", "IVD", "植入", "耗材", "械企", "药监"],
    "bio": ["生物", "医药", "新药", "临床", "疫苗", "基因", "细胞", "抗体", "试验"],
    "material": ["材料", "石墨烯", "超导", "合金", "电池", "光伏", "钙钛矿"],
    "finance": ["证券", "股票", "A股", "券商", "基金", "利率", "融资", "退市", "市值", "财报", "银行", "央行", "债", "评级"],
    "world": ["美国", "欧洲", "法国", "德国", "日本", "英国", "俄罗斯", "乌克兰", "联合国", "WTO", "关税"],
    "climate": ["气候", "碳排放", "新能源", "风电", "光伏", "气温", "环保"],
    "health": ["麻疹", "疫情", "病毒", "公共卫生", "WHO", "疾控", "医院"],
}


def classify(text: str, tags: list[str]) -> list[str]:
    blob = text + " " + " ".join(tags)
    scored = []
    for topic, words in TOPIC_RULES.items():
        score = sum(blob.count(w) for w in words)
        if score:
            scored.append((score, topic))
    scored.sort(reverse=True)
    picked = [t for s, t in scored[:2]]
    return picked or ["world"]


def load_titles() -> dict[tuple[str, str, str], dict]:
    """(date, colcode, issue) -> {title, published_at}"""
    out = {}
    if not LOG.exists():
        return out
    with LOG.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            try:
                col = COLUMNS[row["栏目"].strip()]
                issue = int(row["期号"].strip())
            except (KeyError, ValueError):
                continue
            out[(row["日期"].strip(), col, issue)] = {
                "title": row["标题"].strip(),
                "time": row["时间"].strip(),
                "note": (row.get("备注") or "").strip(),
            }
    return out


def parse_source_line(line: str) -> list[dict]:
    body = line.split("：", 1)[-1].strip()
    items = []
    for part in re.split(r"[、,，]", body):
        m = re.match(r"(.+?)\s*[（(](\d{4}-\d{2}-\d{2})[)）]", part.strip())
        if m:
            items.append({"name": m.group(1).strip(), "url": None, "date": m.group(2)})
        elif part.strip():
            items.append({"name": part.strip(), "url": None, "date": None})
    return items


def parse_post(txt: Path) -> dict | None:
    raw = txt.read_text(encoding="utf-8-sig").strip()
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if not lines:
        return None
    m = re.match(r"【(.+?)\s*·\s*No\.(\d+)】", lines[0])
    if m:
        col_name, issue = m.group(1).strip(), int(m.group(2))
        col = COLUMNS.get(col_name)
        body_lines = lines[1:]
    else:
        # 早期稿件没有栏目头：按文件名后缀 + 覆盖表推断
        col = COL_BY_SUFFIX.get(txt.stem.split("-")[-1])
        ov = OVERRIDES.get(txt.stem, {})
        issue = int(ov.get("issue", 1))
        col_name = next((k for k, v in COLUMNS.items() if v == col), "")
        body_lines = lines
    if not col:
        return None

    paras, tags, sources, cta = [], [], [], ""
    for ln in body_lines:
        if ln.startswith("#"):
            tags = [t for t in re.split(r"\s+", ln) if t.startswith("#")]
            continue
        if ln.startswith("来源"):
            sources = parse_source_line(ln)
            continue
        if ln.startswith("关注我"):
            cta = ln
            continue
        paras.append(ln)

    takeaway = ""
    for i, p in enumerate(paras):
        if re.match(r"关你什么事\s*[：:]", p):
            takeaway = p
            paras.pop(i)
            break
        # 有的稿子把「关你什么事」单独写成一行问句，答案在下一段
        if re.match(r"^(那)?(它)?关你什么事\s*[？?：:]?$", p):
            nxt = paras[i + 1] if i + 1 < len(paras) else ""
            takeaway = nxt or p
            paras.pop(i)
            if nxt:
                paras.pop(i)
            break
    question = ""
    for i in range(len(paras) - 1, -1, -1):
        if paras[i].endswith("？") and len(paras[i]) <= 80:
            question = paras.pop(i)
            break

    date = txt.parent.name
    slot = txt.stem.split("-")[0]
    hhmm = f"{slot[:2]}:{slot[2:]}"
    return {
        "date": date,
        "slot": hhmm,
        "column": col,
        "column_name": col_name,
        "issue": issue,
        "lead": paras[0] if paras else "",
        "body": paras[1:] if len(paras) > 1 else [],
        "takeaway": takeaway,
        "question": question,
        "cta": cta,
        "sources": sources,
        "tags": tags,
    }


def collect_images(day: Path, stem: str, slug: str, date: str) -> list[dict]:
    """标准三图优先；老稿件按 <slot>-*.png 取，同名多版本取最高版本。"""
    picked: list[tuple[str, Path]] = []
    for role in ("poster", "data", "split"):
        p = day / f"{stem}-{role}.png"
        if p.exists():
            picked.append((role, p))

    if not picked:
        slot = stem.split("-")[0]
        groups: dict[str, list[tuple[int, Path]]] = {}
        for p in sorted(day.glob(f"{slot}-*.png")):
            m = re.search(r"-v(\d+)$", p.stem)
            base = p.stem[: m.start()] if m else p.stem
            groups.setdefault(base, []).append((int(m.group(1)) if m else 1, p))
        ordered = [max(vers) for vers in groups.values()]
        ordered.sort(key=lambda vp: (0 if re.search(r"(czd|qy|ck|lgc|poster)$", vp[1].stem) else 1, vp[1].stem))
        for i, (_ver, path) in enumerate(ordered[:3]):
            picked.append(("cover" if i == 0 else f"extra{i}", path))

    dst_dir = ROOT / "assets" / "img" / date
    dst_dir.mkdir(parents=True, exist_ok=True)
    images = []
    for role, src in picked:
        dst = dst_dir / f"{slug}-{role}.png"
        shutil.copyfile(src, dst)
        images.append({
            "file": f"assets/img/{date}/{slug}-{role}.png",
            "role": "cover" if role == "poster" else ("extra" if role.startswith("extra") else role),
            "credit": "自制",
            "license": "own",
        })
    return images


def main() -> None:
    titles = load_titles()
    made = 0
    for day in sorted(p for p in SRC.iterdir() if p.is_dir()):
        date = day.name
        for txt in sorted(day.glob("*.txt")):
            body = parse_post(txt)
            if not body:
                continue
            key = (date, body["column"], body["issue"])
            meta = titles.get(key, {})
            if not meta:
                continue
            slug = f"{date}-{txt.stem}"
            title = meta.get("title") or body["lead"][:24]
            pub_time = meta.get("time") or body["slot"]
            try:
                published_at = datetime.strptime(f"{date} {pub_time}", "%Y-%m-%d %H:%M").isoformat()
            except ValueError:
                published_at = f"{date}T{body['slot']}:00"

            images = collect_images(day, txt.stem, slug, date)

            post = {
                "id": slug,
                "date": date,
                "slot": body["slot"],
                "published_at": published_at,
                "column": body["column"],
                "issue": body["issue"],
                "kind": "deep",
                "title": title,
                "lead": body["lead"],
                "body": body["body"],
                "takeaway": body["takeaway"],
                "question": body["question"],
                "cta": body["cta"],
                "sources": body["sources"],
                "tags": body["tags"],
                "topics": classify(body["lead"] + " " + " ".join(body["body"]) + " " + title, body["tags"]),
                "images": images,
                "xhs": {"published": bool(meta), "url": None},
                "note": meta.get("note", ""),
                "updated_at": datetime.now().isoformat(timespec="seconds"),
            }
            out = ROOT / "data" / "posts" / date
            out.mkdir(parents=True, exist_ok=True)
            (out / f"{slug}.json").write_text(
                json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n"
            )
            made += 1
            print(f"  + {date} {body['column']} No.{body['issue']:03d}  {title}")

    print(f"\n同步完成：{made} 条")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
