# -*- coding: utf-8 -*-
"""weekly_mp.py -- 公众号出稿：data/weekly.js -> weekly/mp/issue-NNN/（article.md + article.html + meta.json）

用户裁定 2026-12-02（D1/D2/D3）：输出目录 weekly/mp/issue-NNN/；封面=固定品牌图（公众号素材库手动选用）；
发布=手动贴（微信无免费群发 API，自动化到「稿件就绪」为止）。

版面（P5，第 10 期起；2026-12-04 预览返工五条用户令）：①meta(标题/摘要 -> meta.json) ②身份条
③📈 本周大盘（只出编辑判断文字；免责口径句不再内嵌——统一并入文末；查法说明行整删——
「这类文字」不上版面，2026-12-04 用户令；主编按已废；12-05 七轮骨架：段标加粗、程序派生的
「核对范围」句收尾）④📖 深读两栏（国际生态/国产生态两个
板块分组渲染，跨中标「兼容国际库」；卡面不挂类别小标——两栏外没有第三个板块）⑤🌐 CTA 卡
(品牌深色卡推广站点) + 尾注（口径句+性质/边界句统一免责，一起放文章最后）。
1-9 期走旧版面（主编按+平铺深读），回放兼容，「阅读原文」=本期网页版。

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


RISK_COL, RISK_BG = "#F59E0B", "#FFF7ED"      # 风险盒=琥珀（警示惯例）；青绿留作品牌与正向
COL_LABELS = (("intl", "🌐 国际生态"), ("cn", "⭐ 国产生态"))
_P15 = "font-size:15px;line-height:1.7;color:%s;" % INK     # 大盘正文行（行距九轮收紧 1.85→1.7：大盘是速览块，比深读正文紧一档）
_PCARD = "font-size:14px;line-height:1.7;color:%s;" % INK  # 琥珀卡内段首句（九轮瘦身：卡内小正文一号）
_PITEM = "font-size:13px;line-height:1.7;color:#44403C;"   # 清单流式行（九轮瘦身：查完即走的核对清单，小字弱化不抢正文）


def _market(rec):
    """本周大盘板块（第 10 期起替代主编按）：只出编辑判断文字——口径免责句统一挪到文末尾注、
    查法说明行整删（2026-12-04 用户令）。**分段保留**（同日用户令「要保持分段」）：
    lens.text 以空行分段（lens_norm 统一），逐段 <p>。
    2026-12-05 七轮骨架（用户令「读者看完要知道干啥」）：段首标签（一句话/动手/留意/知道）加粗成段标
    ——动手=琥珀、其余=品牌青绿（色即语义，同风险盒惯例）；程序派生的「核对范围」句（rec.lens.scope）
    接在最末、小字弱化。无标签的段沿用旧版纯文字 <p>（1-9 期无 lens，渲染字节不变）。
    八轮（用户令「本周大盘能不能更加吸引人」）：版面给层次，外层色盒撤掉——
    一句话=大字标题（段标小字置于其上）；动手=琥珀行动卡（条目段「· 」逐条成行挂在段首句下，
    同深读「风险观察点」盒的装法）；留意/知道=常规段（段标加粗，条目缩进成行）；核对范围=小字收尾。
    条目段归组=FZ.lens_groups（与网页同式）。
    九轮（用户令「占的篇幅太大」）：瘦身不动内容——清单不再一条一行占 10 段，改成**一段流式**
    （「· 」内联分隔，13px 小字，md 底稿不变仍一点一行）；段距 16→10、卡内 14px/1.7、正文行距 1.85→1.7。"""
    L = rec.get("lens") or {}
    paras = [p for p in (L.get("text") or "").split("\n\n") if p.strip()]
    scope = (L.get("scope") or "").strip()
    hm, hh = _h("本周大盘", "📈")
    groups = FZ.lens_groups(paras)

    def _md(g):
        lab, body, items = g
        return "\n".join([f"**{lab}：**{body}" if lab else body] + [f"{FZ.LENS_ITEM} {x}" for x in items])

    md = hm + "\n\n".join(_md(g) for g in groups) + (f"\n\n*{scope}*" if scope else "") + "\n" if groups else hm
    h = [hh]
    for i, (lab, body, items) in enumerate(groups):
        top = "0" if i == 0 else "10px"                      # 首组顶格，其后段距 10px（九轮：16 收紧）
        # 九轮瘦身：条目改一段流式（「· 」内联分隔）——10 行清单 → 一段；md 底稿仍一点一行不变
        its = (f'<p style="margin:5px 0 0;{_PITEM}">'
               + " ".join(f"{FZ.LENS_ITEM} {esc(x)}" for x in items) + "</p>\n") if items else ""
        if lab == "一句话":
            h.append(f'<p style="margin:{top} 0 4px;font-size:12px;font-weight:bold;color:{BRAND};'
                     f'letter-spacing:2px;">{esc(lab)}</p>\n')
            h.append(f'<p style="margin:0;font-size:17px;font-weight:bold;line-height:1.65;color:#111827;">'
                     f'{esc(body)}</p>\n' + its)
        elif lab == "动手":
            h.append(f'<section style="background:{RISK_BG};border-left:3px solid {RISK_COL};'
                     f'border-radius:0 8px 8px 0;padding:9px 12px;margin:{top} 0 0;">\n'
                     f'<p style="margin:0;{_PCARD}"><strong style="color:{RISK_COL};">{esc(lab)}：</strong>'
                     f'{esc(body)}</p>\n{its}</section>\n')
        elif lab:
            h.append(f'<p style="margin:{top} 0 0;{_P15}"><strong style="color:{BRAND};">{esc(lab)}：</strong>'
                     f'{esc(body)}</p>\n{its}')
        else:
            h.append(f'<p style="margin:{"0" if i == 0 else "10px"} 0 0;{_P15}">{esc(body)}</p>\n{its}')
    if scope:
        lab, body = FZ.lens_label(scope)
        s = f'<strong style="color:{SUB};">{esc(lab)}：</strong>{esc(body)}' if lab else esc(scope)
        h.append(f'<p style="margin:8px 0 0;font-size:12px;color:{SUB};line-height:1.7;">{s}</p>\n')
    return md, "".join(h)


def _colbar(label):
    """两栏分组小标（公众号版面）：比主标题轻一级，色=品牌，无 emoji 之外的装饰。"""
    return (f"**{label}**\n",
            f'<p style="margin:18px 0 8px;font-size:14px;font-weight:bold;color:{BRAND};'
            f'letter-spacing:1px;">{esc(label)}</p>\n')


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

    md = [f"### {a.get('title') or ''}\n"]
    if fn:
        md.append(f"`{fn}`" + ("（兼容国际库）" if a.get("sub") == "兼容国际库" else "") + "\n")
    h = [f'<section style="border:1px solid {LINE};border-radius:10px;padding:14px 16px;margin:16px 0;">\n']
    if not a.get("col"):
        # 1-9 期回放路径字节不变；两栏版（第 10 期起）深读只有国际/国产两个板块，
        # 卡面不再挂类别小标（2026-12-04 用户令），版面分组交给栏别条
        h.append(f'<p style="margin:0 0 6px;font-size:12px;color:{BRAND};">{esc(a.get("tag") or "")}</p>\n')
    h.append(f'<p style="margin:0 0 2px;font-size:16px;font-weight:bold;color:{INK};line-height:1.5;">{esc(a.get("title") or "")}</p>\n')
    h.append(f'<p style="margin:0 0 10px;font-size:12px;color:{SUB};">{esc(fn)}</p>\n')
    if a.get("sub") == "兼容国际库":
        h.append(f'<p style="margin:-6px 0 10px;"><span style="display:inline-block;font-size:11px;'
                 f'color:{BRAND};border:1px solid {BRAND};border-radius:999px;padding:1px 8px;">兼容国际库</span></p>\n')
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
    """文末统一免责（2026-12-04 用户令：免责声明统一放到文章最后）+ 可见性修订（同日用户
    反馈「最终的免责声明没看到」）：第 10 期起口径句+性质/边界句合并进带边框的「免责声明」盒；
    1-9 期无 lens，渲染字节不变。"""
    t = (f"数据截至 {rec['date']}：文中数字为第 {rec['no']} 期发刊时点读数，"
         f"项目最新状态以站内档案为准；选型有风险，采用前请以官方仓库与安全通告为准。")
    disc = ((rec.get("lens") or {}).get("disc") or "").strip()
    if not disc:
        return (f"---\n*{t}*\n",
                f'<p style="margin:18px 0 0;font-size:12px;color:{SUB};line-height:1.7;">{esc(t)}</p>\n')
    md = f"---\n**免责声明**\n\n*{disc}*\n\n*{t}*\n"
    h = (f'<section style="background:{BG};border:1px solid {LINE};border-radius:8px;'
         f'padding:12px 14px;margin:16px 0 0;">\n'
         f'<p style="margin:0 0 6px;font-size:12px;font-weight:bold;color:{SUB};">免责声明</p>\n'
         f'<p style="margin:0;font-size:12px;color:{SUB};line-height:1.7;">{esc(disc)}</p>\n'
         f'<p style="margin:6px 0 0;font-size:12px;color:{SUB};line-height:1.7;">{esc(t)}</p>\n</section>\n')
    return md, h


def build_article(rec, ov):
    """返回 (md, html_body, meta)。所有数字取自 rec；ov 只允许纯文本（标题/摘要）。
    第 10 期起新版面（rec 带 lens）：身份条 → 📈 本周大盘（只出判断文字）→ 📖 深读两栏
    （国际生态/国产生态两板块，跨中标「兼容国际库」，卡面无类别小标）→ CTA → 尾注
    （口径句+性质/边界句统一免责）；1-9 期走旧版面（主编按+平铺深读），回放兼容。"""
    md, h = [], []
    md.append(f"# 数据库开源生态周刊 · 第 {rec['no']} 期\n\n")
    idmd, idh = _idbar(rec)
    md.append(idmd); h.append(idh)
    if (rec.get("lens") or {}).get("text"):
        m, x = _market(rec)                       # 第 10 期起：大盘板块替主编按
        md.append(m); h.append(x)
    else:
        m, x = _note(ov)                          # 1-9 期回放：主编按（mp.note）
        md.append(m); h.append(x)
    hm, hh = _h("本期深读", "📖")
    md.append(hm); h.append(hh)
    deep = rec.get("deep") or []
    if (rec.get("lens") or {}).get("text") and deep and all(a.get("col") for a in deep):
        for col, label in COL_LABELS:             # 两栏分组：国际栏在前，国产栏在后
            grp = [a for a in deep if a.get("col") == col]
            if not grp:
                continue
            cmd, chh = _colbar(label)
            md.append(cmd); h.append(chh)
            for a in grp:
                m, x = _deep_card(a)
                md.append(m); h.append(x)
    else:
        for a in deep:
            m, x = _deep_card(a)
            md.append(m); h.append(x)
    for part in (_cta(rec), _foot(rec)):
        md.append(part[0]); h.append(part[1])

    title = ov.get("title") or (rec.get("deep") or [{}])[0].get("title") or f"数据库开源生态周刊 · 第 {rec['no']} 期"
    digest = ov.get("digest")
    if not digest:
        if rec.get("no", 0) >= 10:
            # 主编按已废（2026-12-04 用户令）：摘要不再回退导读派生，草稿 mp.digest 必填（冻结闸同款）
            sys.exit(f"第 {rec['no']} 期 mp.digest 必填（主编按已废，摘要不再回退导读派生）——草稿补 mp.digest")
        digest = strip_tags((rec.get("lede") or [["", ""]])[0][1]).strip()   # 1-9 期回放兼容（D1 不追溯）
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


def assert_neutral(*texts):
    """判断腔+股票术语（P5，第 10 期起）：放心/担心/该升级… 与 回撤/放量/假摔/横盘/题材… 零容忍
    ——大盘只用中性词、平实词汇的行业分析口吻。与冻结侧 slim_gate.JUDGE_BAN/PERSONA_BAN 同表
    （import FZ 共用，双闸同一词源；digest 只在此侧受检——上轮「AI 题材」即从摘要溜入，教训 12-05）。"""
    blob = "\n".join(texts)
    for w in FZ.JUDGE_BAN:
        assert w not in blob, f"[三查] 判断腔「{w}」不入公众号稿（只用中性词描述已发生的变化）"
    for w in FZ.PERSONA_BAN:
        assert w not in blob, f"[三查] 股票分析术语「{w}」不入公众号稿（大盘不用股市行话，12-05 用户令）"


def assert_no_sev(*texts):
    """定级闸的 mp 侧孪生（12-05 八轮；与冻结侧 slim_gate.SEV_BAN 同表）：大盘/标题/摘要不得给新通告定级
    ——数据里没有新通告本身的级别（底稿 sev=项目史上最严重的一条，第 9 期窗口 rqlite 新通告实为中危）。
    只查大盘段与标题摘要；深读正文不查（那里转述的是官方通告原文）。"""
    m = FZ.SEV_BAN.search("\n".join(texts))
    assert not m, (f"[三查] 给新通告定了级别「{m.group(0)}」——数据里没有新通告本身的级别，"
                   f"只写「新披露安全通告」（12-05 八轮）")


def word_count(text):
    return len(" ".join(text.split()))


def run_checks(rec, md, meta, out_dir=None):
    full_md = md
    assert_numbers(full_md, rec)
    assert "为什么本期选它" not in full_md, "精简纪律文本混入"
    assert not any(lab == "规模" for lab, _ in rec.get("lede") or []), "导读仍有「规模」行"
    assert_tone(meta["title"], meta["digest"], full_md)   # 第六闸：三查——黑话/极字/绝对词/裸清一色
    if rec.get("no", 0) >= 10:
        assert_neutral(meta["title"], meta["digest"], full_md)   # P5：判断腔词表（大盘中性词纪律）
        assert_no_sev(meta["title"], meta["digest"], full_md.split("本期深读", 1)[0])   # 八轮：大盘/标题/摘要不给定级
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
    # 反例 4：判断腔词（P5，第 10 期起专用闸）——放心/担心/该升级…必拦
    for bad in ("大盘很稳，不用担心", "该升级了", "建议尽快跟进"):
        try:
            assert_neutral(bad)
            raise AssertionError(f"反例未拦截：{bad}")
        except AssertionError as e:
            assert "判断腔" in str(e), e
    assert_neutral("本周共涨 1,000 星，热度铺得比较开")                  # 正例不误伤
    # 反例 5：股票分析术语（12-05 六轮用户令「大盘不要用股票分析的术语」）——必拦（含摘要溜词）
    for bad in ("AI 题材量能没散", "筹码集中在一仓", "尾盘拉升", "大盘回撤是假摔", "引擎层在放量"):
        try:
            assert_neutral(bad)
            raise AssertionError(f"反例未拦截：{bad}")
        except AssertionError as e:
            assert "股票分析术语" in str(e), e
    assert_neutral("升温的是引擎层，降温的是明星项目")                  # 正例：平实说法不误伤
    # 正例：条目切分与网页版同式（；切分、句号省略）
    assert _items("A；B。；C") == ["A", "B", "C"], _items("A；B。；C")
    # 新版面冒烟（P5）：lens 记录（第 10 期形状）——大盘板块上、主编按下、两栏分组、兼容国际库标签
    fake = {"no": 99, "date": "2026-12-08", "snap": "20261201", "total": 11946,
            "lede": [], "glance": {}, "onelines": [],
            "deep": [{"fn": "a/pg", "col": "intl", "sub": "", "tag": "监控",
                      "title": "PG 工具", "body": ["一句话是什么。", "适合谁：运维；风险观察点：单机"],
                      "panel": [["Star", "1k"], ["本周增星", "+10"]]},
                     {"fn": "b/tikv", "col": "cn", "sub": "兼容国际库", "tag": "内核/引擎",
                      "title": "TiKV", "body": ["一句话是什么。", "适合谁：KV；风险观察点：复杂"],
                      "panel": [["Star", "2k"], ["本周增星", "+20"]]}],
            "lens": {"text": "一句话：大盘共涨 100 星。\n\n动手：a/pg 与 b/tikv 新披露安全通告，在用的核对补丁版本：\n\n"
                              "· a/pg（示例项目）\n\n· b/tikv（示例项目）\n\n留意：a/pg 官方仓本周发了新版本。\n\n"
                              "第三段：c/mix 也在涨。",
                     "disc": "口径句。", "links": [], "scope": "核对范围：只核 GitHub 上的通告。"}}
    md2, body2, meta2 = build_article(fake, {"digest": "第 99 期摘要。"})
    assert "本周大盘" in md2, "新版面缺大盘板块"
    assert md2.count("大盘共涨 100 星。") == 1 and "第三段：c/mix 也在涨。" in md2, \
        "大盘分段文字须逐段保留（空行分段，12-04 用户令）"
    assert ('<p style="margin:10px 0 0;font-size:15px;line-height:1.7;color:#1F2937;">第三段：c/mix 也在涨。</p>'
            in body2), "无标签的段沿用纯文字 <p>（不误加段标）"
    assert "核对范围：只核 GitHub 上的通告。" in md2 and "只核 GitHub 上的通告。" in body2, \
        "程序派生的核对范围句须接在大盘末尾"
    assert md2.index("核对范围") > md2.index("第三段") and md2.index("核对范围") < md2.index("本期深读"), \
        "核对范围句=大盘最后一段（在深读之前）"
    assert ('<p style="margin:8px 0 0;font-size:12px;color:#6B7280;line-height:1.7;">'
            '<strong style="color:#6B7280;">核对范围：</strong>只核 GitHub 上的通告。</p>') in body2, \
        "核对范围句小字弱化（九轮：段距 10→8）"
    # 七轮骨架（12-05 用户令「读者看完要知道干啥」）：md 段标加粗；八轮（「能不能更加吸引人」）html 给层次——
    # 一句话=大字标题、动手=琥珀行动卡+清单、无标签段=纯文字 <p>
    assert "**动手：**a/pg 与 b/tikv 新披露安全通告" in md2 and "**一句话：**大盘共涨 100 星。" in md2, \
        "md 段标须加粗"
    assert md2.count("\n· ") == 2 and "\n· a/pg（示例项目）\n· b/tikv（示例项目）\n" in md2, \
        "md 清单条目挂在动手段首句下（一点一行）"
    assert ('<p style="margin:0 0 4px;font-size:12px;font-weight:bold;color:#0F766E;letter-spacing:2px;">一句话</p>\n'
            '<p style="margin:0;font-size:17px;font-weight:bold;line-height:1.65;color:#111827;">大盘共涨 100 星。</p>'
            in body2), "一句话=大字标题（17px 加粗，段标小字在其上）"
    assert ('<section style="background:#FFF7ED;border-left:3px solid #F59E0B;border-radius:0 8px 8px 0;'
            'padding:9px 12px;margin:10px 0 0;">\n'
            '<p style="margin:0;font-size:14px;line-height:1.7;color:#1F2937;">'
            '<strong style="color:#F59E0B;">动手：</strong>a/pg 与 b/tikv' in body2), \
        "动手=琥珀行动卡（段标琥珀加粗；九轮：卡内 14px、段距 16→10）"
    assert ('<p style="margin:5px 0 0;font-size:13px;line-height:1.7;color:#44403C;">'
            '· a/pg（示例项目） · b/tikv（示例项目）</p>' in body2), \
        "九轮瘦身：清单改一段流式（「· 」内联分隔，不再一条一行占 10 段；md 底稿不变仍一点一行）"
    assert ('<section style="background:#ECF5F4;border-left:3px solid #0F766E;border-radius:0 8px 8px 0;'
            'padding:11px 13px;margin:0 0 8px;">') not in body2, "八轮：大盘外层色盒撤掉"
    assert '<strong style="color:#0F766E;">留意：</strong>' in body2, "留意/知道=常规段（段标品牌色加粗）"
    # 定级闸的 mp 侧孪生（12-05 八轮）：标题/摘要/大盘段给新通告定级 → 必拦；深读正文不受检
    for bad in ("11 个项目新披露高危安全通告", "nocodb 新披露严重通告，在用的核对补丁"):
        try:
            assert_no_sev(bad)
            raise AssertionError("反例未拦截：给定级 " + bad)
        except AssertionError as e:
            assert "定了级别" in str(e), e
    assert_no_sev("11 个项目新发了安全通告", "在用的核对补丁版本")   # 正例：不给出级别的不误伤
    assert "免责声明" in body2 and "免责声明" in md2, "文末免责声明盒须带标签（12-04 用户令：要看得见）"
    assert md2.index("免责声明") > md2.index("zqf20096327"), "免责声明盒须在文末（CTA 之后）"
    assert "按图索骥" not in md2 and "想自己查证" not in md2, "查法说明行须删除（12-04 用户令：这类文字不上版面）"
    assert "口径句" not in md2.split("本期深读")[0], "免责口径句不得内嵌大盘板块（统一文末）"
    assert md2.index("口径句") > md2.index("观测站"), "口径句须并入文末统一免责区（CTA 之后）"
    assert "主编按" not in md2 and "主编按" not in body2, "新版面不该有主编按"
    assert "国际生态" in body2 and "国产生态" in body2, "新版面缺两栏分组"
    assert "兼容国际库" in body2, "国产栏跨中项目缺「兼容国际库」标签"
    assert "监控" not in body2 and "内核/引擎" not in body2, \
        "两栏版卡面不得挂类别小标（深读只有国际/国产两个板块，12-04 用户令）"
    assert meta2["digest"] == "第 99 期摘要。", "no≥10 摘要未走草稿 mp.digest"
    assert_numbers(md2, fake)
    assert_self_contained(wrap_html(body2))
    print("[PASS] weekly_mp selftest：数字对账/自包含/三查+判断腔/篇幅/双渲染一致/两栏大盘冒烟/反例拦截 全绿")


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
