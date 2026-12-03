# -*- coding: utf-8 -*-
"""weekly_mp.py -- 公众号出稿：data/weekly.js -> weekly/mp/issue-NNN/（article.md + article.html + meta.json）

用户裁定 2026-12-02（D1/D2/D3）：输出目录 weekly/mp/issue-NNN/；封面=固定品牌图（公众号素材库手动选用）；
发布=手动贴（微信无免费群发 API，自动化到「稿件就绪」为止）。

五版块（12-03 用户令「砍导读/情报/速览，只要深读」）：①meta(标题/摘要 -> meta.json)
②身份条 ③主编按(草稿 mp.note 可选覆盖，开篇钩子) ④深读三篇(芯片+是什么/适合谁/风险条目化)
⑤CTA 卡(品牌深色卡推广站点) + 尾注(数据截至口径+免责)。「阅读原文」=本期网页版。

纪律（与网页版同源同规矩）：
  - 数字唯一源 = data/weekly.js 冻结记录（panel/速览/情报/总数逐字取自记录，selftest 逐 token 对账）；
  - 正文零 <a>（公众号外链不可点：项目名纯文本 + 站内搜提示；互动只留「阅读原文」）；
  - HTML 全内联样式（微信编辑器剥 class/style 块），无 script/link/外链资源，单文件自包含；
  - 三查闸（12-03 用户令）：极字修辞/选稿流程黑话/硬绝对词零容忍，「清一色」必须带「几乎」；
  - 标题 ≤64 字、摘要 ≤120 字、正文 ≤3,750 字（selftest 断言）。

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


LEDE_STYLE = {"看点": (BRAND, BRAND_SOFT, "🟢"), "风险": ("#DC2626", "#FEF2F2", "🔴")}
RISK_COL, RISK_BG = "#F59E0B", "#FFF7ED"      # 风险盒=琥珀（警示惯例）；青绿留作品牌与正向


def _lede(rec):
    mds, hs = [], []
    for lab, txt in rec.get("lede") or []:
        plain = strip_tags(txt).strip()
        mds.append(f"**{lab}**｜{plain}\n")
        col, bg, emoji = LEDE_STYLE.get(lab, (BRAND, BG, ""))
        hs.append(f'<section style="background:{bg};border-left:3px solid {col};'
                   f'border-radius:0 8px 8px 0;padding:10px 12px;margin:0 0 10px;">\n'
                   f'<p style="margin:0;font-size:15px;line-height:1.8;color:{INK};">'
                   f'<strong style="color:{col};">{emoji} {esc(lab)}</strong>　{esc(plain)}</p>\n</section>\n')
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


def _chips(panel):
    """深读数字芯片（公众号版面）：4 枚关键数字大字上卡——大数字才值得占视觉；
    许可证/活跃度等次要信号留在网页版 panel 8 格，公众号不重复。"""
    d = dict(panel or [])
    picks = [("Star", d.get("Star")), ("本周增星", d.get("本周增星")),
             ("7 天提交", d.get("7天提交")), ("最新发版", d.get("最新发版"))]
    chips = [f'<section style="display:inline-block;background:{BG};border:1px solid {LINE};'
             f'border-radius:8px;padding:5px 12px;margin:0 6px 6px 0;">'
             f'<p style="margin:0;font-size:11px;color:{SUB};">{esc(k)}</p>'
             f'<p style="margin:0;font-size:15px;font-weight:bold;color:{BRAND};">{esc(str(v))}</p>'
             f'</section>' for k, v in picks if v]
    return ("<section>" + "".join(chips) + "</section>\n") if chips else ""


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
    chips = _chips(a.get("panel"))
    if sig:
        md.append(f"> {sig}\n")                       # md 审稿通道保全文（含许可/活跃度）
    if chips:
        h.append(chips)                               # html 读感通道只上 4 枚关键数字

    def box(md_label, items, col, bg, txt_col=None):
        """条目块装盒（公众号版面）：适合谁=青绿盒、风险=琥珀盒——色即语义。"""
        m = f"**{md_label}**\n" + "".join(f"- {t}\n" for t in items)
        hl = (f'<section style="background:{bg};border-left:3px solid {col};'
              f'border-radius:0 8px 8px 0;padding:9px 12px;margin:12px 0 0;">\n'
              f'<p style="margin:0 0 5px;font-size:13px;font-weight:bold;color:{col};">{md_label}</p>\n')
        hl += "".join(f'<p style="margin:0 0 5px;font-size:14px;line-height:1.7;color:{txt_col or INK};">· {esc(t)}</p>\n'
                      for t in items)
        hl += "</section>\n"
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
        h_whats.append(f'<p style="margin:0 0 6px;font-size:15px;line-height:1.85;color:{INK};">{esc(p)}</p>\n')
    md += m_whats
    h += h_whats
    if who is not None:
        mw, hw = box("👥 适合谁", who, BRAND, BRAND_SOFT)
        md.append(mw)
        h.append(hw)
    if risks is not None:
        mr, hr = box("⚠ 风险观察点", risks, RISK_COL, RISK_BG)
        md.append(mr)
        h.append(hr)
    tail = f"→ 完整档案与信号面板：站内搜「{fn.split('/')[-1]}」"
    md.append(f"*{tail}*\n")
    h.append(f'<p style="margin:10px 0 0;font-size:12px;color:{SUB};">{esc(tail)}</p>\n</section>\n')
    return "".join(md), "".join(h)


def _cta(rec):
    """CTA 推广卡（12-03 用户令「美化」）：品牌深色卡=全刊唯一深底色块（收尾压轴），
    三枚白透芯片 + 大字 URL + 白底二维码位。数字仍取 rec.total（数字对账照管）。"""
    total = f"{rec.get('total', 0):,}"
    feats = [f"{total} 个项目档案", "17 库生态", "每周更新"]
    lines = ["按类目 / 数据库 / 能力筛选，快速定位你要的工具",
             "项目对比 12 维并排；星趋势 / 安全通告 / 停维预警每周快照可回溯"]
    md = "---\n**🌐 数据库开源生态观测站**\n\n" + "｜".join(feats) + "\n"
    md += "".join(f"- {b}\n" for b in lines)
    md += f"**{SITE_URL}**\n\n（复制到浏览器打开；「阅读原文」直达本期网页版）\n"
    h = (f'<section style="background:{BRAND};border-radius:12px;padding:18px 16px;margin:24px 0 0;'
         f'text-align:center;">\n'
         f'<p style="margin:0;font-size:17px;font-weight:bold;color:#FFFFFF;">🌐 数据库开源生态观测站</p>\n'
         f'<p style="margin:10px 0 0;">'
         + "".join(f'<span style="display:inline-block;background:rgba(255,255,255,.14);'
                   f'border-radius:999px;padding:4px 12px;margin:0 3px;font-size:12px;color:#FFFFFF;">'
                   f'{esc(f)}</span>' for f in feats)
         + '</p>\n'
         f'<section style="margin:12px 0 0;background:rgba(255,255,255,.10);border-radius:8px;'
         f'padding:10px 12px;text-align:left;">\n')
    for b in lines:
        h += (f'<p style="margin:0 0 4px;font-size:13.5px;line-height:1.7;color:rgba(255,255,255,.92);">'
              f'· {esc(b)}</p>\n')
    h += (f'</section>\n'
          f'<p style="margin:14px 0 2px;font-size:15px;font-weight:bold;color:#FFFFFF;'
          f'word-break:break-all;">{esc(SITE_URL)}</p>\n'
          f'<p style="margin:0;font-size:12px;color:rgba(255,255,255,.75);">复制到浏览器打开 · 「阅读原文」直达本期网页版</p>\n'
          f'<section style="margin:14px 0 0;background:#FFFFFF;border-radius:10px;padding:12px;">\n'
          f'<p style="margin:0;font-size:12px;color:{SUB};">长按识别二维码 · 直达观测站</p>\n'
          f'<p style="margin:8px 0 2px;font-size:36px;letter-spacing:6px;color:{BRAND};'
          f'border:1px dashed {BRAND};border-radius:8px;padding:14px 0;">▦ ▣ ▦</p>\n'
          f'<p style="margin:2px 0 0;font-size:11px;color:{SUB};">（占位：贴稿时插入 weekly/mp/qr-site.png）</p>\n'
          f'</section>\n</section>\n')
    return md, h


def _foot(rec):
    t = (f"数据截至 {rec['date']}：文中数字为第 {rec['no']} 期发刊时点读数，"
         f"项目最新状态以站内档案为准；选型有风险，采用前请以官方仓库与安全通告为准。")
    return (f"---\n*{t}*\n",
            f'<p style="margin:18px 0 0;font-size:12px;color:{SUB};line-height:1.7;">{esc(t)}</p>\n')


def build_article(rec, ov):
    """返回 (md, html_body, meta)。所有数字取自 rec；ov 只允许纯文本（标题/摘要/主编按）。"""
    md, h = [], []
    md.append(f"# 数据库开源生态周刊 · 第 {rec['no']} 期\n\n")
    for part in (_idbar(rec), _note(ov), _h("本期深读", "📖")):
        md.append(part[0]); h.append(part[1])
    for a in rec.get("deep") or []:
        m, x = _deep_card(a)
        md.append(m); h.append(x)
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


# ---- 第六闸（12-03 用户令「三查」）：中立性硬拦 ---------------------------------
# 只拦「凭感觉加码」的修辞（极字/硬绝对词/裸清一色）与内部选稿黑话；
# 有数字背书、限定了范围的数据判断（冠军/最快/最猛/无一例外…）走人工分诊不进闸。
FLOW_JARGON = r"板块席|事件席|类别席|保底|冷却名单|类别轮盘|轮值|冻结"   # 选稿流程话不上公众号
RHETORIC = r"极[强快高大低多少冷热深重]"                  # 极字修辞：证据数字已在同句，「极」是加戏
HARD_ABS = r"顶级|极致|绝对|完美|彻底|永远|史上|全网最|无与伦比|首屈一指|遥遥领先|碾压"
BARE_QYS = r"(?<!几乎)清一色"                            # 清一色必须带「几乎」留余地


def assert_tone(*texts):
    blob = "\n".join(texts)
    for pat, why in ((FLOW_JARGON, "选稿流程黑话"), (RHETORIC, "极字强修辞"),
                     (HARD_ABS, "硬绝对词"), (BARE_QYS, "清一色未带几乎")):
        m = re.search(pat, blob)
        assert not m, f"[三查] {why}：{m.group(0)!r} 不入公众号稿"


def word_count(text):
    return len(" ".join(text.split()))


def run_checks(rec, md, meta, out_dir=None):
    full_md = md
    assert_numbers(full_md, rec)
    assert "为什么本期选它" not in full_md, "精简纪律文本混入"
    assert not any(lab == "规模" for lab, _ in rec.get("lede") or []), "导读仍有「规模」行"
    assert_tone(meta["title"], meta["digest"], full_md)   # 第六闸：三查——黑话/极字/绝对词/裸清一色
    assert len(meta["title"]) <= 64, f"标题 {len(meta['title'])} 字 >64"
    assert len(meta["digest"]) <= 120, f"摘要 {len(meta['digest'])} 字 >120"
    n = word_count(strip_tags(re.sub(r"[#>|*`\-]", " ", full_md)))
    # 上限 3,750 沿用；12-03 版面令砍导读/情报/速览后实测 ~3,000，上限即天花板，下限防版块缺失
    assert n <= 3750, f"正文 {n} 字 >3750"
    assert n >= 800, f"正文 {n} 字 <800（版块疑似缺失）"
    # 双渲染一致哨兵：与网页版 dist 深读条目数对账（dist 未建时跳过，打印提示）
    dp = os.path.join(ROOT, "dist", "weekly", str(rec["no"]), "index.html")
    if os.path.exists(dp):
        web = io.open(dp, encoding="utf-8").read()
        seg = web.split("本期深读", 1)[1].split("本周速览", 1)[0]
        n_web_li = seg.count("<li>")
        # mp 版 12-03 起只有深读产条目，CTA 也有 "- " 行——锚到 CTA 标题前只数深读
        n_mp_items = len(re.findall(r"\n- ", "\n" + full_md.split("本期深读", 1)[1].split("观测站", 1)[0]))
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
    # 反例 3：三查闸——极字/流程黑话/硬绝对词/裸清一色/冻结黑话 必拦
    for bad in ("官方响应极快", "板块席给 pgrust", "顶级工程设计",
                "增星最快已清一色是 MCP", "数据冻结于第 9 期"):
        try:
            assert_tone(bad)
            raise AssertionError(f"反例未拦截：{bad}")
        except AssertionError as e:
            assert "三查" in str(e), e
    assert_tone("最新发版 v1.18.0 · 已几乎清一色 · 数据截至 2026-12-01")   # 正例不误伤
    # 正例：条目切分与网页版同式（；切分、句号省略）
    assert _items("A；B。；C") == ["A", "B", "C"], _items("A；B。；C")
    print("[PASS] weekly_mp selftest：数字对账/自包含/三查/篇幅/双渲染一致/反例拦截 全绿")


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
