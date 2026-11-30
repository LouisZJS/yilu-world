# 驿路看世界 · 每日新闻站

和「看世界号」小红书共用同一条生产线：每天早上出稿时顺手写一份 JSON，网站和小红书两个出口。
**一条数据，两处发布；网站不另抓新闻、不另写稿。**

- 线上地址：本地跑通，托管待定（见文末）
- 技术栈：Python 3.10+ 标准库，零依赖；纯静态 HTML/CSS/JS
- 版式：旧报纸（新闻纸纹理、宋体标题、朱红印章、图片正片叠底）；右上角日历可翻旧报
- 数据：`data/posts/*.json`（深读）+ `data/briefs/*.json`（快讯）+ `data/headlines.json`（网站标题）

## 目录

```
看世界站/
├─ sync_posts.py      看世界号稿件 → data/posts + assets/img（只读源目录）
├─ fetch_briefs.py    RSS → data/briefs/<date>.json（标题+一句摘要+原文链接）
├─ build.py           data → dist/（页面、RSS、搜索索引、sitemap）
├─ serve.py           本地预览
├─ update.py          每日一条龙：sync → fetch → build [--commit]
├─ data/
│  ├─ posts/<date>/<slug>.json     一篇深读一个文件
│  ├─ briefs/<date>.json           当天快讯数组
│  └─ headlines.json               网站标题（按 id；与小红书标题分开）
├─ assets/img/<date>/              封面 / 信息图 / 对比图
├─ static/                         style.css · app.js · favicon.svg · paper.jpg
├─ tools/make_textures.py          生成纸张/网点/印章素材（numpy + Pillow）
├─ dist/                           构建产物（不进 git，含 calendar.json）
```

## 每天怎么更新

```powershell
cd D:\小红书ai专栏\看世界站
python update.py
```

或分三步：

```powershell
python sync_posts.py      # 把新发的小红书稿同步成 JSON
python fetch_briefs.py    # 抓当天快讯（可重复跑，自动去重）
python build.py           # 生成 dist/
python serve.py           # http://127.0.0.1:8765 预览
```

> 用 `D:\Learning\.venv\Scripts\python.exe` 也行，脚本零依赖，任何 3.10+ 的 Python 都能跑。

## 标题：网站不跟小红书标题走

小红书的标题要钩子、要情绪；这个站**不要标题党**——标题一句话说清「这条新闻里对我最有用的信息」。

两种写法，任选：

1. `data/headlines.json`（推荐，集中管理）：

```json
{
  "2026-11-30-2030-ck": "美国一银行被接管，25万美元内存款全额保障"
}
```

2. 直接写进稿件 JSON：`"headline": "两融新规：存量不强制了结，新开仓收紧"`。

优先级：稿件 `headline` → `headlines.json` → 小红书原 `title`（会偏钩子，只作兜底）。
`update.py` 每天会列出没有网站标题的稿子，提醒补齐。

## 站点长什么样

| 路径 | 内容 |
| --- | --- |
| `/` | 头条 + 今日其余 + 快讯 + 领域/日期侧栏；右上角日期点开是日历 |
| `/post/<id>.html` | 文章页：正文、关你什么事、留个话口、信息图、来源、上下篇 |
| `/column/<slug>.html` | 四个栏目：财知道 / 前沿 / 此刻 / 冷观察 |
| `/topic/<topic>.html` | 领域页：AI、芯片、航天、医疗器械、生物医药…… |
| `/2026/11/30/index.html` | 按日归档（永久链接，一天都不丢） |
| `/archive/index.html` | 按月归档 |
| `/briefs.html` | 全部快讯（按日分组，双栏） |
| `/feed.xml` | RSS 订阅 |
| `/calendar.json` | 有稿日期 → 条数；右上角日历读它 |
| `/search.json` | 搜索索引（Ctrl+K 或 `/` 唤起） |

## 一篇深读的 JSON 长这样

```json
{
  "id": "2026-11-30-2030-ck",
  "headline": "美国一银行被接管，25万美元内存款全额保障",
  "date": "2026-11-30",
  "published_at": "2026-11-30T20:52",
  "column": "CK",
  "issue": 3,
  "title": "美国又倒一家银行，储户的钱怎么办",
  "lead": "当地时间 11 月 27 日晚，FDIC 关闭了……",
  "body": ["第一段", "第二段"],
  "takeaway": "关你什么事：25 万美元以内的存款由 FDIC 兜底……",
  "question": "你更在意银行的存款利率，还是它的安全性？",
  "sources": [{"name": "Reuters", "url": "…", "date": "2026-11-27"}],
  "tags": ["#银行", "#存款保险"],
  "topics": ["finance", "world"],
  "images": [
    {"file": "assets/img/2026-11-30/x-poster.png", "role": "cover", "credit": "自制", "license": "own"},
    {"file": "assets/img/2026-11-30/x-data.png", "role": "data", "credit": "自制", "license": "own"}
  ]
}
```

`column`：`CZD` 财知道 / `QY` 前沿 / `CK` 此刻 / `LGC` 冷观察。
`topics`：`ai` `chip` `space` `medtech` `bio` `material` `finance` `world` `health` `climate`。
`role`：`cover`（封面，进入列表/头条）/ `data`（信息图）/ `split`（对比图）。

## 纸张与印刷素材

```powershell
python tools/make_textures.py     # 需要 numpy + Pillow
```

- `static/paper.jpg`：1600² 新闻纸，纸浆不匀、纤维、霉斑、两圈咖啡渍；**不画贯穿整页的折痕**，避免在网页上压字。
- `static/halftone.png`、`static/stamp-touban.png`、`static/seal.png`：备用印刷素材。
  头版章与文末方印目前用 CSS 画（缩到 50px 也不糊），需要更强的做旧感时可换回图片。
- 图片统一 `grayscale + 轻微 sepia + mix-blend-mode: multiply`，白色融进纸色，像直接印在纸上。

## 发布到线上（二选一）

**A. GitHub Pages（最省事，Actions 只做构建）**

1. 建仓库并推上去（`dist/` 在 `.gitignore` 里，不需要提交）。
2. 仓库 Settings → Pages → Source 选 **GitHub Actions**。
3. 已带 `.github/workflows/pages.yml`：push 到 `main` 自动构建部署。
4. 在仓库 Settings → Secrets and variables → Actions → Variables 里加 `SITE_BASE`，
   值填 `https://<用户名>.github.io/<仓库名>`（用户主页仓库则填 `https://<用户名>.github.io`）。

**B. Cloudflare Pages**

- 连接同一仓库：Build command `python build.py`，Output directory `dist`，
  环境变量 `PYTHON_VERSION=3.12`、`SITE_BASE=https://你的域名`。
- 或本地 `npx wrangler pages deploy dist` 直接传产物（不需要构建环境）。

> 没有自己的域名也能先跑；`SITE_BASE` 只影响 RSS / sitemap / og:image 里的绝对地址。

**每天自动更新**：本地 06:45 出稿后跑 `python update.py --commit` 再 `git push`；
也可用 Windows 任务计划程序在固定时间执行同一句。抓新闻留在本地，Actions 只构建。

## 图片与版权约定

- 题图/信息图自产（复用看世界号封面模板），`credit=自制`、`license=own`。
- 外部图只用官方新闻稿、机构资料包、Wikimedia 等可核实来源，`credit` + `license` 必填。
- 快讯只存标题、一句摘要、原文链接，**不转载正文**；深读为事实概括 + 解读 + 来源。
- `/about.html` 写明个人观察定位、来源归属与删除通道。

## 检查清单（改完跑一遍）

```powershell
python build.py
python tools/test_site.py     # 站内链接 404 + 搜索（需 Playwright + 本机 Edge）
python tools/audit.py         # 390 / 768 / 1280 三档横向溢出（同上）
```

手动过一眼：右上角日期 → 日历弹层能翻月、有稿日期带红点、点一天能跳到当天、Esc/点外面能关。

> 构建本身零依赖；两个自检脚本要 `pip install playwright` 并 `playwright install msedge`，不想装可以只跑 `build.py`。

## 待办

- [ ] 定域名与托管（GitHub Pages 或 Cloudflare Pages）
- [ ] 把 `SITE_BASE` 换成正式地址
- [ ] 域名下来后补 `CNAME` / 自定义域
- [ ] 每日定时任务（本机 06:45 出稿后自动 build + push）
- [ ] 深读数量上来后再加「同题聚合」和「编辑精选」
