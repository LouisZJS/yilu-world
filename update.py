# -*- coding: utf-8 -*-
"""每日更新一条龙：同步稿件 → 抓快讯 → 重建站点（可选提交 git）。

    python update.py                 # 全量更新
    python update.py --no-fetch      # 不抓 RSS（断网或只想重建）
    python update.py --commit        # 更新后按日期提交一次
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
PY = sys.executable


def run(script: str, *args: str) -> None:
    print(f"\n== {script} ==", flush=True)
    code = subprocess.run([PY, str(ROOT / script), *args], cwd=ROOT).returncode
    if code != 0:
        print(f"!! {script} 失败（exit {code}），后面的步骤没有执行")
        sys.exit(code)


def check_headlines() -> None:
    """网站标题与小红书标题分开：缺 headline 的稿子会退回小红书原题（可能偏标题党）。"""
    hp = DATA / "headlines.json"
    if not hp.exists():
        return
    try:
        hl = json.loads(hp.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"!! data/headlines.json 读取失败：{exc}")
        return

    ids = sorted(p.stem for p in (DATA / "posts").glob("*/*.json"))
    missing = [i for i in ids if i not in hl]
    if missing:
        print("\n注意：以下稿子没有网站标题，会退回小红书原题（可能偏标题党）：")
        for i in missing:
            print(f"  - {i}")
        print("  在 data/headlines.json 里按 id 补一条简洁、点明实际信息的标题。")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true", help="跳过 RSS 抓取")
    ap.add_argument("--commit", action="store_true", help="构建完成后 git 提交")
    a = ap.parse_args()

    run("sync_posts.py")
    if not a.no_fetch:
        run("fetch_briefs.py")
    run("build.py")
    check_headlines()

    if a.commit:
        msg = f"update: {datetime.now():%Y-%m-%d %H:%M}"
        subprocess.run(["git", "add", "-A"], cwd=ROOT, check=True)
        subprocess.run(["git", "commit", "-m", msg], cwd=ROOT, check=True)
        print(f"\n已提交：{msg}")

    print("\n本地预览： python serve.py  ->  http://127.0.0.1:8765")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
