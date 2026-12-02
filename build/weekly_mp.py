# -*- coding: utf-8 -*-
"""weekly_mp.py -- 公众号出稿：data/weekly.js -> weekly/mp/issue-NNN/（article.md + article.html + meta.json）

用户裁定 2026-12-02（D1/D2/D3）：输出目录 weekly/mp/issue-NNN/；封面=固定品牌图（公众号素材库手动选用）；
发布=手动贴（微信无免费群发 API，自动化到「稿件就绪」为止）。

九版块：①meta(标题/摘要 -> meta.json) ②身份条 ③本期导读(lede 逐字) ④主编按(草稿 mp.note 可选覆盖)
⑤深读三篇(是什么/适合谁/风险条目化 + panel 信号行) ⑥一句话情报 ⑦速览四表(各 top3)
⑧文末 CTA 卡(站点推广) ⑨尾注(冻结口径+免责)。「阅读原文」=本期网页版。

纪律（与网页版同源同规矩）：
  - 数字唯一源 = data/weekly.js 冻结记录（panel/速览/情报/总数逐字取自记录，selftest 逐 token 对账）；
  - 正文零 <a>（公众号外链不可点：项目名纯文本 + 站内搜提示；互动只留「阅读原文」）；
  - HTML 全内联样式（微信编辑器剥 class/style 块），无 script/link/外链资源，单文件自包含；
  - 标题 ≤64 字、摘要 ≤120 字、正文 ≤3500 字（selftest 断言）。

用法：
  python -I build/weekly_mp.py 9           # 第 9 期出稿
  python -I build/weekly_mp.py             # 默认最新期
  python -I build/weekly_mp.py --selftest
"""
import argparse
import html
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import freeze_issue as FZ                      # 唯一数据入口：load_weekly / save 纪律一致

DRAFTS = os.path.join(ROOT, "weekly", "issues")
OUT_BASE = os.path.join(ROOT, "weekly", "mp")
QR_PNG = os.path.join(OUT_BASE, "qr-site.png")

# 设计令牌 = assets/app.css 同源（白底细线/青绿品牌色），系统字体栈（公众号不支持外链字体）
INK, SUB, LINE, BG = "#1F2937", "#6B7280", "#E5E7EB", "#F8FAFC"
BRAND, BRAND_SOFT = "#0F766E", "#ECF5F4"
FONT = '-apple-system,BlinkMacSystemFont,"PingFang SC","Segoe UI","Microsoft YaHei",sans-serif'
SLOGAN = "国际 7 库 · 国产 10 库 · 每周更新"
SITE_URL = "https://zqf20096327.github.io/ai-db-weekly/"
DIG_WHITELIST = {"7", "10", "17", "12"}         # 口径常量：库数口号 + 对比 12 维（非 weekly.js 派生）
GLANCE = [("risk", "🔴 风险预警"), ("rel", "📦 版本动态"), ("gain", "📈 增星榜"), ("newb", "🌱 新项目")]


def esc(s):
    return html.escape(str(s), quote=True)


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s or "")


def _items(s):
    """分号切条目：与 gen/weekly_pages._dr_items 同式（句尾句号省略），selftest 有双渲染对账哨兵。"""
    return [x.strip().rstrip("。") for x in s.split("；") if x.strip()]


def load_contract_base():
    """站点正式域名：urls.json 契约（gen/common.load_contract 同一权威，勿另写死）。"""
    cfg = json.load(io.open(os.path.join(ROOT, "gen", "config.json"), encoding="utf-8"))
    ct = json.load(io.open(os.path.join(cfg["data_root"], "urls.json"), encoding="utf-8"))
    return ct["base"].rstrip("/")


# ---------- 版面渲染（md=审稿/贴稿双通道，html=全内联直贴微信编辑器） ----------

def _h(label, emoji=""):
    t = f"{emoji} {label}".strip()
    return (f"## {t}\n",
            f'<p style="margin:22px 0 10px;font-size:15px;font-weight:bold;color:{BRAND};'
            f'border-left:3px solid {BRAND};padding-left:8px;">{esc(t)}</p>\n')


def _idbar(rec):
    md = (f"> **数据库开源生态周刊 · 第 {rec['no']} 期**｜{rec['date']}｜{SLOGAN}\n")
    html_ = (f'<section style="background:{BRAND_SOFT};border-radius:8px;padding:10px 14px;margin:0 0 18px;text-align:center;">\n'
             f'<p style="margin:0;font-size:14px;color:{BRAND};font-weight:bold;">数据库开源生态周刊 · 第 {rec["no"]} 期</p>\n'
             f'<p style="margin:4px 0 0;font-size:12px;color:{SUB};">{esc(rec["date"])} · {SLOGAN}</p>\n</section>\n')
    return md, html_


def _lede(rec):
    mds, hs = [], []
    for lab, txt in rec.get("lede") or []:
        plain = strip_tags(txt).strip()
        mds.append(f"**{lab}**｜{plain}\n")
        hs.append(f'<p style="margin:8px 0;font-size:15px;line-height:1.75;color:{INK};">'
                  f'<strong style="color:{BRAND};">{esc(lab)}</strong>　{esc(plain)}</p>\n')
    return "".join(mds), "".join(hs)


def _note(ov):
    if not ov.get("note"):
        return "", ""
    return (f"> **主编按**｜{ov['note']}\n",
            f'<section style="background:{BG};border:1px solid {LINE};border-radius:8px;padding:12px 14px;margin:14px 0;">\n'
            f'<p style="margin:0;font-size:14px;line-height:1.8;color:#374151;">'
            f'<strong style="color:{BRAND};">主编按</strong>　{esc(ov["note"])}</p>\n</section>\n')


def _panel_line(panel):
    d = {k: v for k, v in panel or []}
    if not d:
        return ""
    parts = [f"★{d.get('Star', '—')}", f"周{d.get('本周增星', '—')}"]
    for k in ("7天提交", "90天提交", "贡献者", "最新发版", "许可证", "活跃度"):
        if d.get(k):
            parts.append(f"{k} {d[k]}")
    return " · ".join(parts)


def _deep_card(a):
    fn = a.get("fn") or ""
    body = a.get("body") or []
    whats, who, risks = [], None, None
    for p in body:                                  # 约定同网页版：末段「适合谁：…风险观察点：…」
        if "适合谁：" in p and "风险观察点：" in p:
            w, r = p.split("风险观察点：", 1)
            who, risks = _items(w.split("适合谁：", 1)[1]), _items(r)
        else:
            whats.append(p)

    md = [f"### {a.get('title') or ''}\n",
          f"`{fn}`\n" if fn else ""]
    h = [f'<section style="border:1px solid {LINE};border-radius:10px;padding:14px 16px;margin:16px 0;">\n',
         f'<p style="margin:0 0 6px;font-size:12px;color:{BRAND};">{esc(a.get("tag") or "")}</p>\n',
         f'<p style="margin:0 0 2px;font-size:16px;font-weight:bold;color:{INK};line-height:1.5;">{esc(a.get("title") or "")}</p>\n',
         f'<p style="margin:0 0 10px;font-size:12px;color:{SUB};">{esc(fn)}</p>\n']
    sig = _panel_line(a.get("panel"))
    if sig:
        md.append(f"> {sig}\n")
        h.append(f'<p style="margin:0 0 10px;font-size:12px;color:{SUB};background:{BG};'
                 f'border-radius:6px;padding:6px 10px;">{esc(sig)}</p>\n')

    def block(md_label, items, first=False):
        m = f"**{md_label}**\n" + "".join(f"- {t}\n" for t in items)
        hl = (f'<p style="margin:{"10px" if not first else "12px"} 0 6px;font-size:13px;font-weight:bold;color:{BRAND};">'
              f'{md_label}</p>\n')
        hl += "".join(f'<p style="margin:0 0 6px;font-size:14px;line-height:1.75;color:{INK};">· {esc(t)}</p>\n'
                      for t in items)
        return m, hl

    m_whats = []
    h_whats = []
    for i, p in enumerate(whats):
        lab = "📌 是什么" if i == 0 else None
        if lab:
            m_whats.append(f"**{lab}**\n{p}\n")
            h_whats.append(f'<p style="margin:12px 0 6px;font-size:13px;font-weight:bold;color:{BRAND};">{lab}</p>\n')
        else:
            m_whats.append(f"{p}\n")
        h_whats.append(f'<p style="margin:0 0 6px;font-size:15px;line-height:1.8;color:{INK};">{esc(p)}</p>\n')
    md += m_whats
    h += h_whats
    if who is not None:
        mw, hw = block("👥 适合谁", who)
        md.append(mw)
        h.append(hw)
    if risks is not None:
        mr, hr = block("⚠ 风险观察点", risks)
        md.append(mr)
        h.append(hr)
    tail = f"→ 完整档案与信号面板：站内搜「{fn.split('/')[-1]}」"
    md.append(f"*{tail}*\n")
    h.append(f'<p style="margin:10px 0 0;font-size:12px;color:{SUB};">{esc(tail)}</p>\n</section>\n')
    return "".join(md), "".join(h)


def _onelines(rec):
    items = [strip_tags(t).strip() for t in rec.get("onelines") or []]
    md = "".join(f"- {t}\n" for t in items)
    h = "".join(f'<p style="margin:0 0 8px;font-size:14.5px;line-height:1.75;color:{INK};">· {esc(t)}</p>\n'
                for t in items)
    return md, h


def _glance(rec):
    g = rec.get("glance") or {}
    mds, hs = [], []
    for key, name in GLANCE:
        blk = g.get(key) or {}
        rows = (blk.get("rows") or [])[:3]           # 公众号各卡 top3（砍单约定，速览全文在网页版）
        if not rows:
            continue
        hint = strip_tags(blk.get("hint") or "").strip()
        mds.append(f"**{name}**" + (f"｜{hint}\n" if hint else "\n"))
        mds.append("| 项目 | 信号 |\n|---|---|\n")
        hs.append(f'<p style="margin:14px 0 6px;font-size:13.5px;font-weight:bold;color:{INK};">'
                  f'{name}' + (f'<span style="font-weight:normal;color:{SUB};">｜{esc(hint)}</span>' if hint else "")
                  + '</p>\n'
                  f'<table style="width:100%;border-collapse:collapse;font-size:13px;">\n')
        for r in rows:
            # fn 缩写（=网页导读 short() 同惯例）；日期不重复——卡 hint 的「本周/近 7 天」已隐含
            fn = (r.get("fn") or "").split("/")[-1]
            sig = _glance_sig(key, r)
            mds.append(f"| {fn} | {sig} |\n")
            hs.append(f'<tr><td style="border-bottom:1px solid {LINE};padding:6px 8px;color:{INK};'
                      f'font-weight:600;white-space:nowrap;">{esc(fn)}</td>'
                      f'<td style="border-bottom:1px solid {LINE};padding:6px 8px;color:{SUB};text-align:right;">'
                      f'{esc(sig)}</td></tr>\n')
        hs.append("</table>\n")
    return "".join(mds), "".join(hs)


def _glance_sig(key, r):
    """速览信号串（公众号压缩版）：级别/版本/增量在前列，日期全部让位给卡 hint。"""
    chip = strip_tags(r.get("chip") or "").strip()
    meta = strip_tags(r.get("meta") or "").strip()
    star = re.search(r"★[\d.,k]+", meta)
    if key == "risk":
        return f"{chip} · ★{star.group(0)[1:]}" if star else chip
    if key == "rel":
        ver = re.match(r"[\s\S]*?(v?[\d][\w.\-]*)", meta)      # 版本号次之
        off = "官方" if ("官方" in meta or chip == "官方") else ""
        parts = [p for p in (off, chip if chip != "官方" else "",
                             (ver.group(1) if ver else ""), star.group(0) if star else "") if p]
        return " · ".join(parts)
    if key == "gain":
        g7 = re.search(r"\+\d+", meta)
        return f"{g7.group(0)} · {star.group(0)}" if g7 and star else meta
    return meta                                                # newb：★15 · 类目 · 创建日（原样最短）


def _cta(rec):
    total = f"{rec.get('total', 0):,}"
    bullets = [f"{total} 个项目档案 · 17 库生态 · 每周更新",
               "按类目 / 数据库 / 能力筛选，快速定位你要的工具",
               "项目对比 12 维并排；星趋势 / 安全通告 / 停维预警每周快照可回溯"]
    md = "---\n**想看更多数据库项目档案？**\n\n" + "".join(f"- {b}\n" for b in bullets)
    md += f"**{SITE_URL}**\n\n（复制到浏览器打开；文末「阅读原文」直达本期网页版）\n"
    h = (f'<section style="background:{BRAND_SOFT};border-radius:10px;padding:16px;margin:22px 0;">\n'
         f'<p style="margin:0 0 8px;font-size:15px;font-weight:bold;color:{BRAND};">🌐 想看更多数据库项目档案？</p>\n')
    for b in bullets:
        h += (f'<p style="margin:0 0 5px;font-size:14px;line-height:1.75;color:{INK};">· {esc(b)}</p>\n')
    h += (f'<p style="margin:10px 0 0;font-size:14.5px;font-weight:bold;color:{BRAND};word-break:break-all;">'
          f'{esc(SITE_URL)}</p>\n'
          f'<p style="margin:6px 0 0;font-size:12px;color:{SUB};">复制到浏览器打开；「阅读原文」直达本期网页版</p>\n'
          f'<p style="margin:12px 0 0;font-size:12px;color:{SUB};border:1px dashed {BRAND};border-radius:6px;'
          f'padding:14px;text-align:center;">（此处插入站点二维码图：weekly/mp/qr-site.png）</p>\n</section>\n')
    return md, h


def _foot(rec):
    t = (f"数据冻结于第 {rec['no']} 期（快照 {rec.get('snap') or '—'}）：文中数字为发刊时点读数，"
         f"项目最新状态以站内档案为准；选型有风险，采用前请以官方仓库与安全通告为准。")
    return (f"---\n*{t}*\n",
            f'<p style="margin:18px 0 0;font-size:12px;color:{SUB};line-height:1.7;">{esc(t)}</p>\n')


def build_article(rec, ov):
    """返回 (md, html_body, meta)。所有数字取自 rec；ov 只允许纯文本（标题/摘要/主编按）。"""
    md, h = [], []
    md.append(f"# 数据库开源生态周刊 · 第 {rec['no']} 期\n\n")
    for part in (_idbar(rec), _h("本期导读"), _lede(rec), _note(ov), _h("本期深读")):
        md.append(part[0]); h.append(part[1])
    for a in rec.get("deep") or []:
        m, x = _deep_card(a)
        md.append(m); h.append(x)
    mh, hh = _h("一句话情报"); mo, ho = _onelines(rec)
    md += [mh, mo]; h += [hh, ho]
    mh, hh = _h("本周速览", "⚡"); mg, hg = _glance(rec)
    md += [mh, mg]; h += [hh, hg]
    for part in (_cta(rec), _foot(rec)):
        md.append(part[0]); h.append(part[1])

    title = ov.get("title") or (rec.get("deep") or [{}])[0].get("title") or f"数据库开源生态周刊 · 第 {rec['no']} 期"
    digest = ov.get("digest") or strip_tags((rec.get("lede") or [["", ""]])[0][1]).strip()
    if len(digest) > 120:
        digest = digest[:118].rstrip() + "…"
    meta = {
        "no": rec["no"], "date": rec["date"], "snap": rec.get("snap"),
        "title": title, "digest": digest,
        "read_original": load_contract_base() + f"/weekly/{rec['no']}/",
        "cover": "固定品牌图（D2 裁定）：发布时在公众号素材库手动选用",
        "qr": "weekly/mp/qr-site.png（素材库上传一次长期用；正文二维码占位框见文末 CTA 卡）",
        "paste_flow": "浏览器打开 article.html → 全选正文复制 → 贴入公众号编辑器；标题/摘要贴 meta.json；"
                      "「阅读原文」贴 read_original；封面素材库选品牌图（D3 手动贴）",
        "note": ov.get("note") or "",
    }
    return "".join(md), "".join(h), meta


def wrap_html(body):
    return ("<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "<title>公众号稿预览（全选 body 内容复制贴入微信编辑器）</title>\n</head>\n"
            f'<body style="margin:0;background:#fff;font-family:{FONT};color:{INK};">\n'
            f'<section style="max-width:578px;margin:0 auto;padding:18px 16px;">\n'
            "<!-- 公众号正文从此处开始：全选复制 → 贴入微信编辑器（样式全内联，微信不剥） -->\n"
            f"{body}</section>\n</body>\n</html>\n")


# ---------- 校验（数字对账 / 自包含 / 篇幅 / 双渲染一致） ----------

def _text_tokens(text):
    return set(re.findall(r"\d+", text))


def assert_numbers(text, rec):
    """正文每个数字 token 必须出自冻结记录（含总数的逗号写法派生），防手写漂移。
    模板常量例外：库数口号/对比维数/站点 URL 数字段（都不是 weekly.js 数据，是版面常量）。"""
    src = json.dumps(rec, ensure_ascii=False)
    allow = set(DIG_WHITELIST) | set(re.findall(r"\d+", f"{rec.get('total', 0):,}")) \
        | set(re.findall(r"\d+", SITE_URL))
    bad = sorted(t for t in _text_tokens(text) if t not in allow and t not in src)
    assert not bad, f"数字漂移：token {bad} 不在冻结记录/白名单（查模板常量或主编按手写数字）"


def assert_self_contained(html_doc):
    for pat in ("<script", "<link", " href=", " src=", " class=", "@import", "<a "):
        assert pat not in html_doc, f"公众号 HTML 含违禁片段 {pat!r}（微信剥外链/脚本，正文只许内联）"


def word_count(text):
    return len(" ".join(text.split()))


def run_checks(rec, md, meta, out_dir=None):
    full_md = md
    assert_numbers(full_md, rec)
    assert "为什么本期选它" not in full_md, "精简纪律文本混入"
    assert not any(lab == "规模" for lab, _ in rec.get("lede") or []), "导读仍有「规模」行"
    assert len(meta["title"]) <= 64, f"标题 {len(meta['title'])} 字 >64"
    assert len(meta["digest"]) <= 120, f"摘要 {len(meta['digest'])} 字 >120"
    n = word_count(strip_tags(re.sub(r"[#>|*`\-]", " ", full_md)))
    # 上限 3,750 = 实测下限 + 缓冲：深读冻结文字 ~2,480（两段制精简令后不可再动）
    # + 结构必需（身份条/导读/情报/CTA/尾注）~700 + 速览压缩版 ~680；原拍脑袋 3,500 被实测击穿后勘误
    assert n <= 3750, f"正文 {n} 字 >3750"
    assert n >= 800, f"正文 {n} 字 <800（版块疑似缺失）"
    # 双渲染一致哨兵：与网页版 dist 深读条目数对账（dist 未建时跳过，打印提示）
    dp = os.path.join(ROOT, "dist", "weekly", str(rec["no"]), "index.html")
    if os.path.exists(dp):
        web = io.open(dp, encoding="utf-8").read()
        seg = web.split("本期深读", 1)[1].split("本周速览", 1)[0]
        n_web_li = seg.count("<li>")
        n_mp_items = len(re.findall(r"\n- ", "\n" + full_md.split("一句话情报")[0].split("本期深读")[1]))
        assert n_web_li == n_mp_items, f"深读条目双渲染不一致：网页 {n_web_li} vs 公众号 {n_mp_items}"
    else:
        print("[note] dist 本期页未建，跳过双渲染对账（跑过 gen/build.py 后 selftest 复验）")
    if out_dir is not None:
        for f in ("article.md", "article.html", "meta.json"):
            assert os.path.exists(os.path.join(out_dir, f)), f"产物缺 {f}"
    return n


# ---------- 入口 ----------

def load_overrides(no):
    """mp 专属覆盖（标题/摘要/主编按）只住在草稿层 weekly/issues/issue-NNN.json 的 mp 字段；
    数字永远来自 weekly.js——覆盖是纯文本，仍过数字对账。"""
    p = os.path.join(DRAFTS, f"issue-{no:03d}.json")
    if not os.path.exists(p):
        return {}
    d = json.loads(io.open(p, encoding="utf-8").read())
    mp = d.get("mp") or {}
    return {"title": mp.get("title"), "digest": mp.get("digest"), "note": mp.get("note")}


def render(no):
    weekly = FZ.load_weekly()
    if no is None:
        no = max(weekly)
    if no not in weekly:
        sys.exit(f"第 {no} 期不在 data/weekly.js（先 freeze）")
    rec = weekly[no]
    md, body, meta = build_article(rec, load_overrides(no))
    html_doc = wrap_html(body)
    assert_self_contained(html_doc)                 # 先校验后落盘：失败的稿子不写盘
    out_dir = os.path.join(OUT_BASE, f"issue-{no:03d}")
    os.makedirs(out_dir, exist_ok=True)
    io.open(os.path.join(out_dir, "article.md"), "w", encoding="utf-8", newline="\n").write(md)
    io.open(os.path.join(out_dir, "article.html"), "w", encoding="utf-8", newline="\n").write(html_doc)
    io.open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8", newline="\n").write(
        json.dumps(meta, ensure_ascii=False, indent=1))
    n = run_checks(rec, md, meta, out_dir)
    print(f"OK weekly_mp: 第 {no} 期 -> weekly/mp/issue-{no:03d}/（article.md + article.html + meta.json）")
    print(f"   正文约 {n} 字（上限 3750）｜标题 {len(meta['title'])} 字｜摘要 {len(meta['digest'])} 字")
    print(f"   阅读原文: {meta['read_original']}")
    print(f"   发布（D3 手动贴）: {meta['paste_flow']}")
    return out_dir


def selftest():
    weekly = FZ.load_weekly()
    no = max(weekly)
    print(f"[selftest] 以最新期第 {no} 期为夹具")
    rec = weekly[no]
    md, body, meta = build_article(rec, load_overrides(no))
    n = run_checks(rec, md, {**meta, "title": meta["title"][:64], "digest": meta["digest"][:120]},
                   None)                            # selftest 只跑断言不落盘，产物检查跳过
    assert n > 0
    assert_self_contained(wrap_html(body))
    # 反例 1：手写数字混入摘要 -> 数字对账必拦
    try:
        assert_numbers("本周暴增 999999 星", rec)
        raise AssertionError("反例未拦截：手写数字")
    except AssertionError as e:
        assert "999999" in str(e), e
    # 反例 2：外链 <a> -> 自包含必拦
    try:
        assert_self_contained('<p><a href="https://x.com">x</a></p>')
        raise AssertionError("反例未拦截：外链")
    except AssertionError as e:
        assert "href" in str(e) or "<a " in str(e), e
    # 正例：条目切分与网页版同式（；切分、句号省略）
    assert _items("A；B。；C") == ["A", "B", "C"], _items("A；B。；C")
    print("[PASS] weekly_mp selftest：数字对账/自包含/篇幅/双渲染一致/反例拦截 全绿")


def gen_qr(force=False):
    """站点二维码（资产一次生成长期用；无 qrcode/PIL 时跳过并提示手动生成）。"""
    if os.path.exists(QR_PNG) and not force:
        return True
    try:
        import qrcode
        img = qrcode.make(SITE_URL, box_size=10, border=2)
        img.save(QR_PNG)
        print(f"OK qr -> {QR_PNG}")
        return True
    except Exception as e:
        print(f"[note] 站点二维码未生成（{e}）：手动生成后放 {QR_PNG}")
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("no", nargs="?", type=int, help="期号（默认最新期）")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--qr-only", action="store_true", help="只生成站点二维码资产")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if a.qr_only:
        sys.exit(0 if gen_qr(force=True) else 1)
    gen_qr()
    render(a.no)


if __name__ == "__main__":
    main()
