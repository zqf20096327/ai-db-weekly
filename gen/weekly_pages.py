# -*- coding: utf-8 -*-
"""weekly_pages.py -- /weekly/{n}/ 每期静态页 + /archive.html 往期索引（P7.1/P7.2/P7.13）

数据源 = 仓根 data/weekly.js（freeze_issue 编译产物，唯一全量源——issues/*.json 是缺字段底稿，
只有 no/date/theme/deep，无 lede/nums/glance/onelines/panel，故不读它）。
解析纪律：weekly.js 每行一条 WEEKLY[n] = {...};，逐行 json.loads，期号不一致/解析失败即断言崩。

排版（P7.13 用户令「严格按照之前排版」）：全部沿用旧版 assets/app.css 设计令牌与 hero+三板块
版面（期号行/导读/一句话情报/深读卡/速览四卡），页面壳=common.page_legacy。静态化替代：
  - 旧「点卡片开抽屉读全文」-> <details class="article-card"> 原卡即 summary，展开即正文+信号面板；
  - 旧 data-fn 假链（JS 开抽屉）-> /p/{fn}/ 真卡链；fn 不在活跃集降级纯文本，绝不留站内 404；
  - <code>owner/repo</code> 速览写法与 glance 行 fn 按同一规则补链。
活跃集来自 site/data/all-*.json 分片（数据契约，不读 collect 仓内部文件）。
URL 模式 /weekly/{n}/ 属内容页，归 gen 侧声明（数据 URL 才归 build_site 契约，见 P7.8 注）。

精简令（2026-12-02，用户裁定「版面不动、内容减重复」）：
  - hero 数字条 numline 全线下线（站内统计周周不变，收录数 CTA 按钮已有）；深读卡面 4 格 nums
    下线（展开 panel 8 格的纯子集）；冻结声明不再提「选稿依据」；
  - 第 ≥9 期正文断言两段制：body ≤2 段、无「为什么本期选它」类选题流程话、导读无「规模」行；
  - SEO 门槛 3000→2000。「规模」导读行与统计情报条归数据侧，freeze_issue 第 10 期起不再产出。

两栏制+本周大盘（2026-12-04 用户裁定 P5，第 10 期起；1-9 期走旧版面字节不变；同日预览返工五条用户令）：
  - hero 导读区 → 📈 本周大盘：编辑判断文字 + 直筛真链接（browse.js #hash，冻结记录
    rec.lens.links 程序派生；链接即查证直通车本体，说明文字不上版面）；
  - 深读两栏分组渲染（col 章：🌐 国际生态在前 / ⭐ 国产生态在后；sub=兼容国际库 上标签；
    两栏版卡面不挂类别小标——深读只有国际/国产两个板块）；
  - 免责统一页尾：大盘口径句不再内嵌 hero，改由 issue_html 渲染在页尾（</main> 前）；
  - slim_check 第 ≥10 期加记录合同断言（rec.lens.text/disc 必在、深读 col 章必在）。
  - 2026-12-05 七轮骨架（用户令「读者看完要知道干啥」：骨架=一句话+动手/留意/知道，事件在前）：
    大盘段首标签渲染成导读同款标签芯片（动手=琥珀）；程序派生的「核对范围」句（rec.lens.scope）
    接在大盘最末小字弱化；slim_check 合同加 scope 必在。无标签的段沿用旧版纯文字行。
  - 2026-12-05 八轮吸睛（用户令「本周大盘能不能更加吸引人」）：一句话=大字标题行；动手=琥珀带 +
    条目清单（条目段「· 」归上一个带段标的段渲染）；其余段的条目=缩进清单。
"""
import glob, io, json, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I 隔离模式不自动加脚本目录
import common as C

URL_FIRST = "/weekly/{n}/"
WEEKLY_JS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "weekly.js")

JUMP = re.compile(r'<a href="#" class="jump" data-fn="([^"]+)">(.*?)</a>')
CODE_FN = re.compile(r"<code>([A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*)</code>")
SIDE = {"intl": "国际", "cn": "国产"}
GLANCE_LAB = [("risk", "risk", "🔴", "风险预警"), ("ver", "rel", "📦", "版本动态"),
              ("gain", "gain", "📈", "增星榜"), ("newb", "newb", "🌱", "新项目")]   # (css 类=旧版, 数据键, 图标, 名)
# 七轮骨架段标（与 build/freeze_issue.LENS_LABELS 同表——gen 不 import build，probe 逐位对账防漂移）
LENS_LABELS = ("一句话", "动手", "留意", "知道", "核对范围")


def _lens_label(p):
    """段首标签切分：「动手：xxx」→ ("动手", "xxx")；无标签 → (None, 原文)。"""
    for lab in LENS_LABELS:
        if p.startswith(lab + "：") or p.startswith(lab + ":"):
            return lab, p[len(lab) + 1:].lstrip()
    return None, p


LENS_ITEM = "·"   # 条目段起始符（与 build/freeze_issue.LENS_ITEM 同值，probe 对账）


def _lens_item(p):
    """条目段（「· 正文」）→ 正文；非条目段返回 None（冻结件经 lens_norm 规范，只有这一种写法）。"""
    return p[len(LENS_ITEM) + 1:].strip() if p.startswith(LENS_ITEM + " ") else None


def _lens_groups(paras):
    """大盘段分组（与 build/freeze_issue.lens_groups 同式，probe 对账）：带段标的段起一组，其后的条目段
    归入该组；无段标又非条目的段自成一组。返回 [(段标或 None, 段正文, [条目…]), …]。"""
    groups = []
    for p in paras:
        it = _lens_item(p)
        if it is not None and groups:
            groups[-1][2].append(it)
            continue
        lab, body = _lens_label(p)
        groups.append([lab, body, []])
    return [tuple(g) for g in groups]

# 期号行 + details 卡（静态化新增的微调，视觉零变化）
EXTRA_CSS = """\
.iss-no-row { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.iss-nav { margin-left: auto; display: inline-flex; gap: 14px; font-size: 12px; }
.iss-nav a { color: var(--muted); }
.iss-nav a:hover { color: var(--accent); }
.iss-nav .off { color: var(--line); }
details.article-card { cursor: pointer; }
details.article-card[open] { cursor: default; }
details.article-card > summary { display: flex; flex-direction: column; gap: 8px; list-style: none; }
details.article-card > summary::-webkit-details-marker { display: none; }
details.article-card .dr-article { border-top: 1px dashed var(--line); margin-top: 8px; padding-top: 6px; }
.issue-panel { grid-template-columns: repeat(2,1fr); }
.dr-actions { margin-top: 10px; }
/* 深读正文结构化标签块（12-02）：标签=hero 导读 lede-k 同款令牌，条目字级与 .dr-article p 一致 */
.dr-blk { margin-top: 12px; }
.dr-k { display: block; font-size: 12px; font-weight: 700; color: var(--muted); letter-spacing: 2px; }
.dr-blk p { margin: 6px 0 0; }
.dr-blk ul { margin: 6px 0 0; padding-left: 17px; }
.dr-blk li { font-size: 14px; line-height: 1.75; margin: 5px 0; color: var(--ink); }
"""

# 本周大盘 + 深读两栏（12-04 P5 同日返工）样式——仅第 10 期起页面附加（1-9 期页面字节不变，勿并进 EXTRA_CSS）
TWO_COL_CSS = """\
/* 本周大盘 + 深读两栏（12-04 P5 返工）：直筛真链接行 / 页尾免责卡片 / 栏别小标 */
.mkt-links { margin: 8px 0 0; font-size: 13px; }
.mkt-links a { color: var(--accent); }
.mkt-disc { margin: 16px 0 0; background: var(--card); border: 1px solid var(--line);
            border-radius: 12px; padding: 12px 16px; font-size: 12px; color: var(--muted); line-height: 1.7; }
.col-label { margin: 18px 0 10px; font-size: 14px; font-weight: 700; color: var(--accent); letter-spacing: 1px; }
/* 七轮骨架段标（12-05）：标签列放宽容 3–4 字（一句话/核对范围）；动手=琥珀；核对范围小字弱化 */
.lede .mkt-row { grid-template-columns: 62px 1fr; }
.lede .mkt-row .lede-k { letter-spacing: 1px; white-space: nowrap; }
.lede .mkt-row.k-do .lede-k { color: var(--warn); }
.lede .mkt-row .mkt-scope { font-size: 12px; line-height: 1.7; color: var(--muted); text-align: left; }
/* 八轮吸睛（12-05 用户令「本周大盘能不能更加吸引人」）：一句话=大字标题行；动手=琥珀带 + 条目清单
   （条目段「· 」逐条成行，项目名+一句简介，读者一眼找到自己在用的）；其余段的条目=缩进清单 */
.lede .mkt-row.k-one .lede-k { color: var(--accent); }
.lede .mkt-row.k-one .lede-t { font-size: 19px; font-weight: 600; line-height: 1.55;
                               letter-spacing: -.2px; text-align: left; }
/* 九轮瘦身（12-05 用户令「占的篇幅太大」）：不动内容只收版面——大盘行距 1.85→1.7、行间 gap/卡距收紧；
   清单 13px；≤719px 清单改内联流式（一条一行 → 一段，「· 」内联分隔，与 mp 同式；
   分隔空格用 NBSP——content 里的普通空格会被浏览器空白折叠吞掉，2x 放大实测「·nocodb」零空隙）。
   注意 .lede 行只对第 10 期起页面生效（TWO_COL_CSS 只挂在有 lens 的期），1-9 期 .lede 样式字节不变 */
.lede { gap: 4px; padding: 10px 14px; }
.lede .mkt-row .lede-t { line-height: 1.7; }
.lede .mkt-row.k-do { background: var(--warn-bg); border-left: 3px solid var(--warn);
                      border-radius: 0 8px 8px 0; padding: 7px 10px; margin: 1px 0; }
.lede .mkt-row .mkt-list { margin: 3px 0 0; padding-left: 1.15em; text-align: left;
                           font-size: 13px; line-height: 1.6; }
.lede .mkt-row .mkt-list li { margin: 1px 0; break-inside: avoid; }
.lede .mkt-row.k-do .mkt-list li::marker { color: var(--warn); }
@media (min-width: 720px) { .lede .mkt-row.k-do .mkt-list { columns: 2; column-gap: 28px; } }
@media (max-width: 719px) {
  .lede .mkt-row .mkt-list { padding-left: 0; }
  .lede .mkt-row .mkt-list li { display: inline; margin: 0; }
  .lede .mkt-row .mkt-list li::before { content: "·\\00a0"; color: var(--warn); }
  .lede .mkt-row .mkt-list li::after { content: "\\00a0"; }
}
"""

ARCHIVE_CSS = """\
.iss { border: 1px solid var(--line); border-radius: 12px; background: var(--card);
       padding: 14px 18px; margin-bottom: 12px; box-shadow: var(--shadow); }
.iss-head { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
.iss-no { font-weight: 700; color: var(--accent); }
.iss-head .tags { display: inline-flex; gap: 6px; flex-wrap: wrap; }
.iss-deep { display: grid; gap: 5px; margin-top: 9px; }
.iss-deep .it { display: flex; gap: 9px; align-items: baseline; font-size: 12px; min-width: 0; }
.iss-deep .it .t { color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.iss-deep .it .fn { color: var(--muted); }
@media (max-width: 640px) {
  .iss-deep .it { flex-direction: column; align-items: flex-start; gap: 3px; }
  .iss-deep .it .t { white-space: normal; }
}
"""

def load_weekly():
    """data/weekly.js -> {no: issue}。行格式漂移（freeze_issue 换手笔）会在断言处崩，故意的。"""
    out = {}
    for ln in io.open(WEEKLY_JS, encoding="utf-8"):
        m = re.match(r"WEEKLY\[(\d+)\] = (\{.*\});\s*$", ln)
        if not m: continue
        d = json.loads(m.group(2))
        assert d["no"] == int(m.group(1)), f"weekly.js 期号漂移: 键 {m.group(1)} != no {d['no']}"
        out[d["no"]] = d
    assert out, "weekly.js 一期都没解析到"
    return out

def active_fns(cfg):
    """活跃 fn 集，统一小写。manifest 键全小写（13944/13944），卡物理路径即小写；
    weekly.js 用 GitHub 原始大小写（ClickHouse/ClickHouse），大小写不归一会 100% 假降级。"""
    fns = set()
    for f in glob.glob(os.path.join(cfg["data_root"], "data", "all-*.json")):
        for it in json.load(io.open(f, encoding="utf-8"))["items"]:
            fns.add(it["fn"].lower())
    return fns

def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s or "")

SLIM_NO = 9          # 精简纪律自第 9 期起（1-8 期为已发刊冻结文本，不追溯改写）
SLIM_BAN = ("为什么本期选它", "为什么登上", "为什么选它", "保底席位", "冷却名单", "类别轮盘")

def slim_check(no, d):
    """精简纪律断言：深读两段制（是什么+适合谁/风险）、正文与导读不写选题流程话。
    第 ≥10 期加记录合同断言（P5）：本周大盘板块与两栏章必在（缺=冻结记录残缺，构建即崩）。"""
    if no < SLIM_NO:
        return
    for lab, _ in d.get("lede") or []:
        assert lab != "规模", f"第 {no} 期导读仍有「规模」行（收录数归 CTA 按钮与速览卡，不再进导读）"
    for a in d.get("deep") or []:
        body = a.get("body") or []
        assert len(body) <= 2, f"第 {no} 期 {a.get('fn')} 深读 {len(body)} 段（应 ≤2 段）"
        for p in body:
            hit = next((b for b in SLIM_BAN if b in p), None)
            assert not hit, f"第 {no} 期 {a.get('fn')} 正文含流程话「{hit}」"
    if no >= 10:
        L = d.get("lens") or {}
        assert L.get("text"), f"第 {no} 期缺本周大盘（rec.lens.text）"
        assert L.get("disc"), f"第 {no} 期缺大盘免责口径句（rec.lens.disc）"
        assert L.get("scope"), f"第 {no} 期缺大盘核对范围句（rec.lens.scope，程序派生——12-05 七轮）"
        for a in d.get("deep") or []:
            assert a.get("col") in ("cn", "intl"), f"第 {no} 期 {a.get('fn')} 深读缺两栏章（col）"

# ---------- 内链重写 ----------

def fn_link(fn, act, cfg, cnt):
    """fn -> 卡链接；不在活跃集返回纯文本（降级），永不产站内 404。
    URL 用小写形态=与卡物理路径逐字一致（GH Pages 大小写敏感）。"""
    if not fn: return ""
    key = fn.lower()
    if key in act:
        cnt["g_link"] += 1
        return f'<a href="{C.esc(C.url("/p/" + key + "/", cfg))}">{C.esc(fn)}</a>'
    return C.esc(fn)                             # glance 行降级不计数：源里本就不是链接

def relink(html, act, cfg, cnt):
    """对一段源 HTML 做 jump 假链 + code 仓名两类重写（jump 保 class=jump 虚线样式）。"""
    def jump_sub(m):
        fn, key = m.group(1), m.group(1).lower()
        if key in act:
            cnt["j_link"] += 1
            return f'<a class="jump" href="{C.esc(C.url("/p/" + key + "/", cfg))}">{m.group(2)}</a>'
        cnt["j_drop"] += 1
        return f"<span>{m.group(2)}</span>"
    def code_sub(m):
        fn, key = m.group(1), m.group(1).lower()
        if key in act:
            cnt["c_link"] += 1
            return f'<a href="{C.esc(C.url("/p/" + key + "/", cfg))}"><code>{fn}</code></a>'
        return m.group(0)                       # 不是站内仓（或未收录）保持 code 原样
    return CODE_FN.sub(code_sub, JUMP.sub(jump_sub, html))

# ---------- 整期版面（首页与各期页共用；版面=旧 index.html 原排版静态直出） ----------

def _market_block(d, cfg):
    """本周大盘块（第 10 期起替代导读区）：编辑判断文字 + 直筛真链接（browse.js #hash，
    冻结记录 rec.lens.links 程序派生，编辑零手写）。2026-12-04 预览返工：链接即查证直通车
    本体、说明文字不上版面（删「查证直通车：」前缀与教学句）；免责口径句不再内嵌 hero，
    由 issue_html 统一渲染在页尾。**分段保留**（同日用户令）：lens.text 空行分段，逐段一行。
    2026-12-05 七轮骨架（用户令「读者看完要知道干啥」）：段首标签（一句话/动手/留意/知道）渲染成
    导读同款标签芯片（.lede-k；动手=琥珀）——读者一眼看到「动手」；程序派生的「核对范围」句
    （rec.lens.scope）接在最末、小字弱化。无标签的段沿用旧版纯文字行。
    八轮（用户令「本周大盘能不能更加吸引人」）：版面给层次——一句话=.k-one 大字标题行；
    动手=.k-do 琥珀带，条目段渲染成 .mkt-list 清单；其余段的条目=缩进清单。
    九轮（用户令「占的篇幅太大」）：DOM 不动纯 CSS 瘦身——清单 13px、行距/卡距收紧、
    ≤719px 清单内联流式（一条一行 → 一段）。"""
    L = d.get("lens") or {}
    paras = [p.strip() for p in (L.get("text") or "").split("\n\n") if p.strip()]
    scope = (L.get("scope") or "").strip()
    rows = ""
    for lab, body, items in _lens_groups(paras):
        # 八轮：条目段渲染成清单（动手=琥珀带内的行动清单）；无条目时输出与七轮逐字节相同
        lst = ('<ul class="mkt-list">%s</ul>' % "".join("<li>%s</li>" % C.esc(x) for x in items)) if items else ""
        if lab:
            k = " k-do" if lab == "动手" else (" k-one" if lab == "一句话" else "")
            rows += ('    <div class="lede-row mkt-row%s"><span class="lede-k">%s</span>'
                     '<div class="lede-t">%s%s</div></div>\n' % (k, C.esc(lab), C.esc(body), lst))
        else:
            rows += '    <div class="lede-row"><div class="lede-t">' + C.esc(body) + lst + '</div></div>\n'
    if scope:
        lab, body = _lens_label(scope)
        rows += ('    <div class="lede-row mkt-row"><span class="lede-k">%s</span>'
                 '<div class="lede-t mkt-scope">%s</div></div>\n' % (C.esc(lab or ""), C.esc(body)))
    lk = " · ".join(
        f'<a href="{C.esc(C.url("/projects/", cfg))}#{C.esc(x.get("q") or "")}">{C.esc(x.get("label") or "")}</a>'
        for x in (L.get("links") or []))
    lk_html = (f'    <div class="mkt-links">{lk}</div>') if lk else ""
    return ('    <div class="lede-label">📈 本周大盘</div>\n    <div class="lede">\n'
            + rows.rstrip("\n") + ("\n" + lk_html if lk_html else "") + '\n    </div>')


def _hero(d, act, cfg, cnt, nos, home):
    no = d["no"]
    prev = [x for x in nos if x < no]; nxt = [x for x in nos if x > no]
    iss_nav = ((f'<a href="{C.esc(C.url(URL_FIRST.format(n=prev[-1]), cfg))}">‹ 上一期</a>' if prev
                else '<span class="off">‹ 上一期</span>')
               + (f'<a href="{C.esc(C.url(URL_FIRST.format(n=nxt[0]), cfg))}">下一期 ›</a>' if nxt else "")
               + ("" if home else f'<a href="{C.esc(C.url("/", cfg))}">回到最新</a>')
               + f'<a href="{C.esc(C.url("/archive.html", cfg))}">往期 →</a>')
    lede = "\n".join(
        f'<div class="lede-row"><span class="lede-k">{C.esc(lab)}</span>'
        f'<div class="lede-t">{relink(txt, act, cfg, cnt)}</div></div>'
        for lab, txt in (d.get("lede") or []))
    if (d.get("lens") or {}).get("text"):
        lede_area = _market_block(d, cfg)            # 第 10 期起：大盘替导读
    else:
        lede_area = f'    <div class="lede-label">本期导读</div>\n    <div class="lede">\n{lede}\n    </div>'
    return f"""<section class="hero issue-hero">
    <div class="iss-no-row">
      <div class="issue-no">第 {no} 期 <span class="muted">· {C.esc(d["date"])} · 每周一刊</span></div>
      <span class="iss-nav">{iss_nav}</span>
    </div>
    <div class="h1-row">
      <h1>数据库开源生态周刊</h1>
      <a class="btn primary cta-top" href="{C.esc(C.url("/projects/", cfg))}">浏览 {len(act):,} 个项目档案 →</a>
    </div>
    <div class="issue-slogan">国际 7 库 · 国产 10 库 · 每周更新</div>
{lede_area}
  </section>"""

def _dr_items(s):
    """分号切条目（深读结构化 12-02）：每条去首尾空白与句尾句号，空条丢弃。"""
    return [x.strip().rstrip("。") for x in s.split("；") if x.strip()]


def _dr_body(a):
    """深读正文结构化（12-02 用户令「正文别是文字墙」）：文字不变，按既有写作约定拆标签块——
    首段=📌 是什么；含「适合谁：…风险观察点：」的段落拆成 👥/⚠ 两块条目列表；
    无约定的旧稿（第 4 期归档卡等）回退纯 <p>，九期渲染永不崩。"""
    body = a.get("body") or []
    out = []
    for i, p in enumerate(body):
        if "适合谁：" in p and "风险观察点：" in p:
            who_raw, risks_raw = p.split("风险观察点：", 1)
            who = who_raw.split("适合谁：", 1)[1]
            out.append('<div class="dr-blk"><span class="dr-k">👥 适合谁</span><ul>'
                       + "".join(f"<li>{C.esc(t)}</li>" for t in _dr_items(who)) + "</ul></div>")
            out.append('<div class="dr-blk"><span class="dr-k">⚠ 风险观察点</span><ul>'
                       + "".join(f"<li>{C.esc(t)}</li>" for t in _dr_items(risks_raw)) + "</ul></div>")
        else:
            lab = '<span class="dr-k">📌 是什么</span>' if i == 0 else ""
            wrap = ' class="dr-blk"' if lab else ""
            out.append(f"<div{wrap}>{lab}<p>{C.esc(p)}</p></div>")
    return "".join(out)


def _one_card(a, d, act, cfg):
    """单张深读 details 卡（两栏/旧版面共用；1-9 期渲染路径字节不变）。"""
    paras = _dr_body(a)
    panel = ('<div class="issue-panel">' + "".join(
        f'<div class="ip"><div class="k">{C.esc(k)}</div><div class="v mono">{C.esc(v)}</div></div>'
        for k, v in a["panel"]) + "</div>") if a.get("panel") else ""
    fn = a.get("fn") or ""
    card_link = (f'<div class="dr-actions"><a class="btn" href="{C.esc(C.url("/p/" + fn.lower() + "/", cfg))}">'
                 f'项目档案 →</a></div>') if fn.lower() in act else ""
    if a.get("col"):
        # 两栏版（第 10 期起）：深读只有国际生态/国产生态两个板块，卡面不挂类别小标
        # （2026-12-04 用户令）；跨中项目只留「兼容国际库」灰标
        sector_html = ('<div class="sector"><span class="tag gray">兼容国际库</span></div>\n'
                       if a.get("sub") == "兼容国际库" else "")
    else:
        # 1-9 期回放路径：原样渲染（含空 tag 的空 div），字节不变
        sector = C.esc(a.get("tag") or "")
        if a.get("sub") == "兼容国际库":
            sector += ' <span class="tag gray">兼容国际库</span>'
        sector_html = f'<div class="sector">{sector}</div>\n'
    return (f'<details class="article-card">\n<summary>\n{sector_html}'
            f'<h3>{C.esc(a.get("title") or "")}</h3>\n'
            f'<div class="fn mono">{C.esc(fn)}</div>\n'
            f'<p>{C.esc(a.get("summary") or "")}</p>\n'
            f'<div class="read">阅读全文 ↓</div>\n</summary>\n'
            f'<div class="dr-article">\n{paras}\n{panel}\n{card_link}\n'
            f'<div class="small muted" style="margin-top:12px">信号面板冻结于第 {d["no"]} 期'
            f'（快照 {C.esc(d.get("snap") or "—")}）。</div>\n</div>\n</details>')


def _deep_cards(d, act, cfg):
    return "\n".join(_one_card(a, d, act, cfg) for a in d.get("deep") or [])


COL_LABELS = (("intl", "🌐 国际生态"), ("cn", "⭐ 国产生态"))


def _deep_section(d, act, cfg):
    """深读区块：第 10 期起两栏分组（国际在前/国产在后，跨中标「兼容国际库」）；
    1-9 期走旧版面——本函数旧分支与改造前模板逐字节一致（老刊页面一字不变）。"""
    deep = d.get("deep") or []
    if not ((d.get("lens") or {}).get("text") and deep and all(a.get("col") for a in deep)):
        return ('    <section>\n      <div class="sec-title"><h3>📖 本期深读</h3>'
                '<span class="line"></span><span class="muted">国际开源 · 国产开源 · AI×数据库 · 点卡片读全文</span></div>\n'
                '      <div class="grid3 issue-grid">\n'
                + _deep_cards(d, act, cfg) + '\n      </div>\n    </section>')
    parts = ['    <section>\n      <div class="sec-title"><h3>📖 本期深读</h3>'
             '<span class="line"></span><span class="muted">国际/国产两栏 · 点卡片读全文</span></div>']
    for col, label in COL_LABELS:
        grp = [a for a in deep if a.get("col") == col]
        if not grp:
            continue
        parts.append(f'      <div class="col-label">{label}</div>\n      <div class="grid3 issue-grid">\n'
                     + "\n".join(_one_card(a, d, act, cfg) for a in grp) + '\n      </div>')
    parts.append("    </section>")
    return "\n".join(parts)

def _d_item(r, act, cfg, cnt):
    fn = r.get("fn") or ""
    inner = (f'{r.get("chip") or ""} <span class="repo">{C.esc(fn)}</span>'
             f'<span class="d-meta">{r.get("meta") or ""}</span>')
    key = fn.lower()
    if key in act:
        cnt["g_link"] += 1
        return f'<a class="d-item" href="{C.esc(C.url("/p/" + key + "/", cfg))}">{inner}</a>'
    return f'<div class="d-item">{inner}</div>'

def _digest(d, act, cfg, cnt):
    g = d.get("glance") or {}
    out = []
    for key, data_key, emoji, name in GLANCE_LAB:
        blk = g.get(data_key) or {}
        rows = "\n".join(_d_item(r, act, cfg, cnt) for r in blk.get("rows") or [])
        body = rows if rows.strip() else '<div class="d-empty">✓ 本周无相关事件</div>'
        out.append(
            f'<section class="card digest {key}">\n'
            f'<div class="card-head"><h2>{emoji} {name}<span class="hint">{C.esc(blk.get("hint") or "")}</span></h2>\n'
            f'<a class="small" href="{C.esc(C.url("/projects/", cfg))}" style="color:var(--accent)">全部 →</a></div>\n'
            f'<div class="d-list">\n{body}\n</div>\n</section>')
    return "\n".join(out)

def issue_html(d, act, cfg, cnt, nos, home=False):
    """整期版面：hero（期号行/h1/slogan/导读或本周大盘）+ 一句话情报 + 深读卡（10 期起两栏）
    + 速览四卡 + 页尾统一免责（10 期起：大盘口径句，2026-12-04 用户令——免责统一放文章最后）。"""
    onelines = "\n".join(f"<li>{relink(t, act, cfg, cnt)}</li>" for t in d.get("onelines") or [])
    disc = ((d.get("lens") or {}).get("disc") or "").strip()
    disc_html = f'\n    <div class="mkt-disc">{C.esc(disc)}</div>' if disc else ""
    return (_hero(d, act, cfg, cnt, nos, home) + f"""
  <main>
    <section>
      <div class="sec-title"><h3>💬 一句话情报</h3><span class="line"></span><span class="muted">知道就好 · 数据自动生成</span></div>
      <div class="card oneline-card"><ul>
{onelines}
      </ul></div>
    </section>
{_deep_section(d, act, cfg)}
    <section>
      <div class="sec-title"><h3>⚡ 本周速览</h3><span class="line"></span><span class="muted">只报变化（事件）· 发刊时冻结 · 状态请查工具页</span></div>
      <div class="grid2">
{_digest(d, act, cfg, cnt)}
      </div>
    </section>{disc_html}
  </main>""")

# ---------- 各期页 ----------

def issue_desc(d):
    first = (d.get("deep") or [{}])[0]
    return (strip_tags(first.get("summary") or "") or "数据库开源项目一周动态：看点、深读与速览。")[:150]

def gen_issue_page(d, act, cfg, ct, out_dir, cnt, nos):
    rel = URL_FIRST.format(n=d["no"])
    p = os.path.join(out_dir, *rel.lstrip("/").split("/"), "index.html")
    css = EXTRA_CSS + (TWO_COL_CSS if (d.get("lens") or {}).get("text") else "")   # 1-9 期页面样式字节不变
    C.dump(p, C.page_legacy(cfg, f"数据库开源生态周刊 · 第 {d['no']} 期", issue_desc(d),
                            ct["base"] + rel, issue_html(d, act, cfg, cnt, nos), "/", css))
    return p

# ---------- 往期索引（旧 archive.html 原排版静态直出） ----------

def archive_html(issues, cfg, ct, out_dir):
    arts = []
    for no, d in sorted(issues.items(), reverse=True):
        th = d.get("theme") or {}
        chips = ""
        if th.get("cat"):
            chips += f'<span class="tag gray">类别轮值 · {C.esc(th["cat"])}</span>'
        if th.get("side"):
            chips += f'<span class="tag gray">{"国产主打" if th["side"] == "cn" else "国际主打"}</span>'
        if any((a.get("sec") == "ai") for a in d.get("deep") or []):
            chips += '<span class="tag">AI×数据库</span>'
        deep = "\n".join(
            f'<div class="it"><span class="sector">{C.esc(a.get("tag") or "")}</span>'
            f'<span class="t">{C.esc(a.get("title") or "")}</span>'
            f'<span class="fn mono">{C.esc(a.get("fn") or "")}</span></div>'
            for a in d.get("deep") or [])
        arts.append(f"""<article class="iss">
  <div class="iss-head">
    <span class="iss-no">第 {no} 期</span>
    <span class="small muted">{C.esc(d["date"])} · 快照 {C.esc(d.get("snap") or "—")}</span>
    <span class="tags">{chips}</span>
    <a class="more-btn" style="margin-left:auto" href="{C.esc(C.url(URL_FIRST.format(n=no), cfg))}">阅读本期 →</a>
  </div>
  <div class="iss-deep">
{deep}
  </div>
</article>""")
    body = f"""<section class="hero" style="padding:30px 0 6px">
    <h1>往期周刊</h1>
    <p>全部往期按期号倒序。深读第 1–9 期按「类别轮值 + 板块主打 + 本周事件」三席选出，第 10 期起两栏两席（国际/国产各一篇）；数字与速览冻结于发刊快照，往期所见即当时所记。</p>
  </section>
  <main>
    <section class="card">
      <div class="card-head"><h2>全部期刊<span class="hint">{len(issues)} 期</span></h2></div>
{"".join(arts)}
    </section>
  </main>
  <footer>往期周刊 · 共 {len(issues)} 期 · 内容与数据冻结于各期快照 · <a href="{C.esc(C.url("/", cfg))}">回到最新期 →</a></footer>"""
    p = os.path.join(out_dir, "archive.html")
    C.dump(p, C.page_legacy(cfg, "往期周刊 · 数据库开源生态观测",
                            "数据库开源生态周刊往期目录：每期看点、深读、一周速览与生态体检，链接直达各期全文。",
                            ct["base"] + "/archive.html", body, "/archive.html", ARCHIVE_CSS))
    return p

# ---------- 入口 ----------

def gen_weekly(cfg, ct, out_dir):
    shutil.rmtree(os.path.join(out_dir, "weekly"), ignore_errors=True)   # 清场：旧期页残留不留死链
    issues = load_weekly()
    nos = sorted(issues)
    act = active_fns(cfg)
    cnt = {"j_link": 0, "j_drop": 0, "c_link": 0, "g_link": 0}
    n_expect = 0
    for no in nos:
        slim_check(no, issues[no])
        gen_issue_page(issues[no], act, cfg, ct, out_dir, cnt, nos)
        n_expect += json.dumps(issues[no], ensure_ascii=False).count("data-fn=")   # dumps 转义引号，按 data-fn= 计
    assert cnt["j_link"] + cnt["j_drop"] == n_expect, \
        f"jump 重写数 {cnt['j_link']+cnt['j_drop']} != 源 data-fn 数 {n_expect}（正则漏抓，查属性顺序）"
    archive_html(issues, cfg, ct, out_dir)
    # 正文可索引门槛：每期剥 script/style 后 >=2000 字（精简令后 3000→2000，2026-12-02）
    for no in nos:
        t = io.open(os.path.join(out_dir, URL_FIRST.format(n=no).lstrip("/"), "index.html"),
                    encoding="utf-8").read()
        txt = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[\s\S]*?</\1>", "", t))
        n = len(" ".join(txt.split()))
        assert n >= 2000, f"第 {no} 期正文仅 {n} 字（<2000）"
    print(f"OK weekly_pages: {len(issues)} 期（/weekly/{{n}}/）+ archive.html（旧版排版静态直出）；"
          f"jump 真链 {cnt['j_link']}、降级 {cnt['j_drop']}；code 补链 {cnt['c_link']}；glance 补链 {cnt['g_link']}")
    return len(issues)

if __name__ == "__main__":
    cfg = C.load_config(); ct = C.load_contract(cfg)
    out_dir = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", cfg["out"]))
    gen_weekly(cfg, ct, out_dir)
