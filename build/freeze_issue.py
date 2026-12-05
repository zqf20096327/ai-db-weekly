#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""周刊冻结与选题日历（2026-10-03 定案：三席轮换制 + 冻结存储）。

用法：
  python build/freeze_issue.py --plan 2                 # 第 2 期选题日历（轮值/候选/事件信号/AI 保底/冷却/速览轮换）
  python build/freeze_issue.py --freeze 1               # 读 weekly/issues/issue-001.json + data/pool.js
                                                         # 冻结数据段 → data/weekly.js（按期号覆盖，幂等可重跑）
  python build/freeze_issue.py --freeze 2 --date 2026-10-06

规则（与定案一致）：
  深读三席 = 类别席（13 周轮盘，弱类别 <8 项不入盘；当前仅「其他」被排除）
           + 板块席（单期国际 / 双期国产主打，硬配额：≥1 篇归属该板块）
           + 事件席（四级优先序：千星停维归档 > 官方重大发版 > critical 新披露 > 增星≥500；
             全落空时回落类别席候选第一名，事件席永不开天窗）
  AI 保底：连续 4 期内至少 1 篇 sec=ai（freeze 缺席则警告）
  冷却：同一项目 90 天内不重复深读（违反则警告）
  速览轮换：单期 增星榜=全站总榜 + 版本动态=官方优先全类别；双期 增星榜=国产榜 + 版本动态=内核优先
存储：data/weekly.js 由本脚本独占写入（对象键幂等）；build/build.py 只产 pool.js/detail.js，互不相扰。
往期数据段冻结不重算（论据冻结、探索实时：文章内嵌数字为发刊快照，页面点开项目看到的才是现状）。

精简令（2026-12-02，用户裁定）：--freeze 第 ≥9 期按两段制出稿并强制闸门——
  深读 body ≤2 段（是什么 + 适合谁/风险观察点）、正文与导读禁选题流程话（为什么本期选它/保底席位/
  冷却名单/类别轮盘）、导读不写「规模」行；数字条 nums（hero 6 项）与深读卡面 nums（4 格）不再产出
  （数字归展开后的 panel 8 格）；一句话情报只留项目级 3 类（增速冠军/内核发版/归档避雷），统计行不产。

两席制（2026-12-05 用户裁定，第 10 期起）：深读恰好两篇 = 国际栏一篇 + 国产栏一篇
  （用户令「只要保留两个项目介绍」——预览第三篇样稿 dbx 下线）；AI 保底窗口检查保留为 warn——
  两席均非 AI×数据库时人工分诊（换稿或记录豁免），不再强制占席；1-9 期三席不追溯。
"""
import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEEKLY_JS = ROOT / "data" / "weekly.js"
DRAFTS = ROOT / "weekly" / "issues"

ANCHOR = date(2026, 9, 29)          # 第 1 期（样刊）
WHEEL = ["备份", "开发库", "内核/引擎", "监控", "建模/设计", "测试/质量",
         "高可用", "连接/代理", "迁移", "安全/审计", "平台", "应用", "管理"]  # 管理=轮盘末位（期1 已写 2 篇客户端，冷启动避让）
CN_AT = 7                            # dbOrder[7:] = 国产 10 库
TOOL_HEAD = 12                       # CATS.slice(0,12) = 功能类（其他不参与）
SEV_CN = {"critical": "严重", "high": "高危", "moderate": "中危", "low": "低危"}

# 与 app.js 的 I 索引表严格一致（勿单方面改动）
I = dict(FN=0, DESC=1, LANG=2, ST=3, FK=4, DB=5, DBS=6, CAT=7, CC=8, AIK=9, O=10,
         SEC=11, CR=12, PU=13, C7=14, C90=15, RV=16, RD=17, SN=18, SW=19, CT=20,
         G7=21, EV=22, LIC=23, HP=24, ARC=25, SL=26, RP=27, STAT=28, ECO=29, PF=30, CS=31)


# ---------- 基础工具（镜像 app.js，口径勿漂移） ----------
def fmtk(n):
    n = n or 0
    if abs(n) >= 10000:
        return f"{n / 1000:.0f}k"
    if abs(n) >= 1000:
        return f"{n / 1000:.1f}k"
    return str(n)


def act(r):
    a = (r[I["C7"]] or 0) * 2 + (15 if (r[I["RD"]] is not None and r[I["RD"]] <= 30) else 0) \
        + min(20, (r[I["CT"]] or 0) // 20)
    return min(100, a)


def dbs_of(r):
    d = r[I["DBS"]]
    if d:
        return d
    return [r[I["DB"]]] if r[I["DB"]] else []


def isna(r):
    return not r[I["DB"]]


# 17 库两栏口径（2026-12-04 用户裁定）：适用库含任一国产库 → 国产栏（同时含国际库子标签「兼容国际库」）；
# 只含国际库 → 国际栏；都不含 → 未归属（未归属不进公众号两栏深读）。dbOrder 前 7=国际、后 10=国产，
# 与 config/db_profiles.py 同源（side_selftest 断言 pool.js/weekly_stats 两处逐位一致）。
INTL_DBS = ("PostgreSQL", "MySQL", "Oracle", "SQLite", "SQL Server", "ClickHouse", "MariaDB")
CN_DBS = ("TiDB", "OceanBase", "PolarDB", "Dameng", "openGauss", "GaussDB",
          "GBase", "TDSQL", "YashanDB", "GoldenDB")


def side_kind(dbs):
    """两栏判定：含国产库→国产；否则含国际库→国际；都不含→未归属。"""
    d = {x for x in (dbs or []) if x}
    if d & set(CN_DBS):
        return "国产"
    if d & set(INTL_DBS):
        return "国际"
    return "未归属"


def side_sub(dbs):
    """国产栏子标签：仅国产库=国产库专属；同时含国际库=兼容国际库；非国产栏返回空。"""
    d = {x for x in (dbs or []) if x}
    if d & set(CN_DBS):
        return "兼容国际库" if d & set(INTL_DBS) else "国产库专属"
    return ""


# 本周大盘（2026-12-04 P4，第 10 期起）：文字=草稿 lens 字段，数字=weekly_lens.py 底稿槽位
# 风格令（2026-12-05 七轮定稿，用户令「读者看完要知道干啥」）：骨架=「一句话 + 动手/留意/知道」
# （+程序派生的「核对范围」收尾）——事件在前、星数在后。动手=安全通告/不兼容变更（谁+做什么+依据的
# 事件），留意=官方发版/新冒头的东西（对谁说、等到什么时候再看），知道=趋势类背景（星数只配进这一档）。
# 依据：星数只说明有人点了星，推不出该做什么——12-05 复盘第 9 期，11 个项目近 7 天新披露安全通告，
# 旧三段式（稳态→趋势→反转）大盘一字未提。口吻仍是行业分析专家、平实词汇、**全禁股票分析术语**
# （PERSONA_BAN 硬拦）；12-04「不替读者判断」令照旧，界线=有没有可查的事件：无凭据的判断腔
# （放心/该升级/建议尽快…）仍拦，有通告或发版日期背书的行动提示放行。单周数据只当线索、结论以
# 连续四周以上读数背书（知道档适用）。
# 八轮（2026-12-05 用户令「本周大盘能不能更加吸引人」）：文案靠对比钩子与辨识度（一句话=581 对 11 的
# 反差；动手=清单，项目名+一句简介，简介须出自周数据行 description），不靠形容词、更不靠给定级
# （SEV_BAN 拦，见下）；版面给层次——一句话=大字标题，动手=琥珀行动卡，留意/知道=常规段，核对范围=小字。
MARKET_MAX = 400     # 篇幅兜底闸（目标 ~300 字：骨架四段，肉=点名+事件+槽位数字）
MARKET_DISC = ("以上数字来自本站 GitHub 周快照（星数对比窗口约一周，发版与安全通告取自 GitHub 上的记录，"
               "仅覆盖站内收录项目），为发刊时点读数；星数反映社区关注度，不等于项目成熟度或生产可用性；"
               "单周波动较大，趋势判断以连续四周以上读数为准；动手与留意条目转述已披露的通告与发版，"
               "打补丁或升级前以官方公告为准；本刊文字由编辑借助 AI 工具辅助撰写，发布前经人工核对，"
               "只记录已发生的变化，不构成预测或选型建议。")
               # 措辞避「冻结」等选稿黑话——该句会渲染进公众号正文，须过 mp 三查闸。
               # 2026-12-04 预览返工：免责统一放文章最后（网页=页尾、公众号=文末尾注），
               # 句中「本板块」改「本刊」——它不再住在大盘板块里。
               # 2026-12-05 五轮：随口吻升级补指标局限（星数=关注度≠成熟度/可用性）与单周波动提示。
               # 2026-12-05 六轮（用户令「免责声明增加 AI 描述」）：补 AI 参与披露——文字由编辑
               # 借助 AI 工具辅助撰写、发布前经人工核对（与出刊流程一致：过目后才发布）。
               # 2026-12-05 七轮（骨架改动手/留意/知道）：来源句补发版与安全通告；动手条目有责任
               # 分量（错报「没事」比不报更糟），补「打补丁或升级前以官方公告为准」。
JUDGE_BAN = ("放心", "担心", "该打补丁", "该升级", "该更新", "该跟进", "该避开", "该入手",
             "建议升级", "建议尽快", "别错过", "值得入手")   # 判断腔词表（用户令：只用中性词）
PERSONA_BAN = ("盘面", "回撤", "放量", "假摔", "权重股", "横盘", "量能", "赛道",
               "题材", "筹码", "尾盘", "操盘", "建仓", "领涨")
# 股票分析术语全禁（12-05 六轮用户令「不要用股票分析的术语」——常用/点缀两级一并作废）；
# 行业分析口吻保留（先结论后数据、单周线索四周结论），词汇改平实（涨/降温/升温/持平/回落/退潮）；
# 冻结侧 lens 闸与 mp 侧 assert_neutral 双闸同表（同 JUDGE_BAN 模式）。
NUM_RE = re.compile(r"(\d[\d,]*)(?:\.(\d+))?\s*(万|[kK])?")     # 千分位/小数/万/k 倍率
LENS_WHITELIST = {7.0, 12.0, 17.0, 45.0, 90.0, 100.0}   # 结构常数：周窗/类别数/库数/新仓窗/首星窗/星阈
LENS_LABELS = ("一句话", "动手", "留意", "知道", "核对范围")   # 七轮骨架段标（核对范围=程序派生句）
EVENT_MIN_NAMED = 3   # 事件不可漏闸：本周有项目新披露安全通告时，大盘至少点名 min(3, 个数) 个
LENS_ITEM = "·"      # 条目段起始符（12-05 八轮：动手/留意段下的清单行，渲染成条目，归上一个带段标的段）
LENS_ITEM_PARENTS = ("动手", "留意", "知道")   # 条目只能挂在这些段下（一句话=一句话，不挂清单）
LENS_ITEMS_MAX = 10  # 条目行数上限（条目行不计入 MARKET_MAX 篇幅——清单只扫不读，与正文不是一种读法）
LENS_ITEM_LEN = 48   # 单条目字数上限（一点一行：项目名+一句简介）
# 定级闸（12-05 八轮）：数据里没有「新通告本身」的级别——sec_worst 是项目史上最严重的一条，不是近 7 天
# 这条新通告的级别（GitHub 实测：第 9 期窗口里 rqlite 新通告只是中危、crate 只是低危）。大盘/标题/摘要
# 不得给新通告写「高危/严重」，只写「新披露安全通告」；要定级须先让采集层记下最新通告的级别（悬账）。
SEV_BAN = re.compile(r"高危|严重(?=级|安全|通告)")

# 安全事件口径（FZ.stats，与网页「一句话情报」同源）：sec = 最新通告发布日在近 7 天（SL ≥ cut7）且项目
# 史上最严重级别为 critical/high（SW）。所以 lens.events.sec 的 sev 字段=史上最严重级别，**不是**新通告级别。


def lens_label(p):
    """段首标签切分（七轮骨架）：「动手：xxx」→ ("动手", "xxx")；无标签 → (None, 原文)。
    渲染层据此把段标做成芯片/加粗——读者一眼看到「动手」。"""
    for lab in LENS_LABELS:
        if p.startswith(lab + "：") or p.startswith(lab + ":"):
            return lab, p[len(lab) + 1:].lstrip()
    return None, p


def _lens_numset(lens):
    """槽位合格集：lens 底稿全部数字叶 + 常用写法变体（千分位在提取时剥、万/k 倍率在提取时乘、
    比值↔百分数互化、短列表长度），外加结构常数白名单。大盘文字的每个数字必须落在集内。"""
    nums = set(LENS_WHITELIST)

    def add(v):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return
        if x != x or x in (float("inf"), float("-inf")):
            return
        nums.add(round(x, 2))
        if abs(x) >= 100:
            nums.add(round(x / 1000, 2))      # 千位简写 12,500 → 12.5k
            nums.add(round(x / 10000, 2))     # 万位简写 12,500 → 1.25 万

    def walk(o, key=""):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k)
        elif isinstance(o, list):
            if o:
                add(len(o))                   # 「近 3 周」类结构小数（weeks/top 长度）
            for x in o:
                walk(x, key)
        elif isinstance(o, bool):
            return
        elif isinstance(o, str):
            # 七轮：动手/留意条目要点名版本与日期（v26.11.6.4-stable / 11-30）——底稿 events 里的
            # 版本号/日期串按同一 NUM_RE 取数值段入集（文字侧同式提取、逐个对账，闸不放松）
            if key in ("ver", "date"):
                nums.update(v for _s, v in _market_numbers(o))
        elif isinstance(o, (int, float)):
            add(o)
            if key.endswith("_ratio") and 0.05 < float(o) < 20:
                nums.add(round(float(o) * 100, 2))          # 1.83x → 183%
                nums.add(round((float(o) - 1) * 100, 2))     # 1.83x → +83%

    walk(lens or {})
    return nums


def _market_numbers(text):
    """提取大盘文字里的数字 token → [(原文, 数值)]（千分位剥逗号、万/k 乘倍率、小数拼接）。"""
    out = []
    for m in NUM_RE.finditer(text):
        whole = m.group(1).replace(",", "")
        if not whole:
            continue
        v = float(whole)
        if m.group(2):
            v += float("0." + m.group(2))
        u = m.group(3)
        if u == "万":
            v *= 10000
        elif u:
            v *= 1000
        out.append((m.group(0).strip(), round(v, 2)))
    return out


_ITEM_RE = re.compile(r"^(?:[·•]\s*|-\s+)(.+)$", re.S)   # 条目段起头：·x / · x / • x / - x


def lens_norm(text):
    """大盘文字分段规范（2026-12-04 用户令「要保持分段」）：任意换行折叠成空行分段
    （\n\n）——编辑在草稿里怎么换行都行，冻结件统一存 \n\n，渲染层按段切分。
    12-05 八轮：条目段（以 · / • / - 起头的段）规范成「· 正文」——冻结件只有一种写法，渲染层只认「· 」。"""
    out = []
    for p in re.split(r"\s*\n\s*", text or ""):
        p = p.strip()
        if not p:
            continue
        m = _ITEM_RE.match(p)
        out.append(LENS_ITEM + " " + m.group(1).strip() if m else p)
    return "\n\n".join(out)


def lens_item(p):
    """条目段（「· 正文」）→ 正文；非条目段返回 None（须是 lens_norm 后的规范段）。"""
    p = p or ""
    return p[len(LENS_ITEM) + 1:].strip() if p.startswith(LENS_ITEM + " ") else None


def lens_groups(paras):
    """大盘段分组（12-05 八轮，mp/网页同式）：带段标的段起一组，其后的条目段（「· 正文」）归入该组；
    无段标又非条目的段自成一组（旧版纯文字）。入参=lens_norm 后按 \\n\\n 切好的段列表；
    返回 [(段标或 None, 段正文, [条目…]), …]。孤儿条目由 slim_gate 拦，这里兜底并入前一组。"""
    groups = []
    for p in paras:
        it = lens_item(p)
        if it is not None and groups:
            groups[-1][2].append(it)
            continue
        lab, body = lens_label(p)
        groups.append([lab, body, []])
    return [tuple(g) for g in groups]


def _market_names(text, rows):
    """文字点到的具体名字集（2026-12-04 预览返工扩容）：项目名（fn 全名或仓名子串，
    大小写不敏感，限本期周数据行）与 17 库名（含 PG/达梦 别名）都算「点名」——
    七轮骨架下点名落在动手/留意段（出通告的项目、发版的官方仓）；库名仍可点（PG、MySQL、TiDB…），
    库名与项目名合计 ≥2 即过，数字仍走槽位对账。返回值=命中的项目 fn 集（事件闸据此数通告项目）。"""
    t = (text or "").lower()
    hit = set()
    for r in rows:
        fn = r[I["FN"]] or ""
        if not fn:
            continue
        short = fn.split("/")[-1].lower()
        if fn.lower() in t or (short and short in t):
            hit.add(fn)
    for db in INTL_DBS + CN_DBS:
        if db.lower() in t:
            hit.add(db)
    if re.search(r"(?<![a-z0-9])pg(?![a-z0-9])", t):   # PG 简写须词边界，pgrust/pgAdmin 不误中
        hit.add("PostgreSQL")
    if "达梦" in t:
        hit.add("Dameng")
    return hit


def market_links(lens, pool):
    """大盘查证直通车（P5，第 10 期起）：程序从 lens 底稿派生 ≤2 条直筛链接，编辑零手写。
    规则：①连涨名单第一名的类别 → #cat=<cat>&sort=stars；②官方仓异动第一名项目的主适用库
    → #db=<db>（17 库序取首个）。label/q 不含数字（免对账）；网页版渲染真链接，公众号只出文字查法。"""
    if not lens:
        return []
    links, seen = [], set()
    by_cat = ((lens.get("nets") or {}).get("streak") or {}).get("by_cat") or {}
    for cat, _n in sorted(by_cat.items(), key=lambda kv: -kv[1]):
        q = "cat=%s&sort=stars" % cat
        links.append({"label": "「%s」连涨名单" % cat, "q": q})
        seen.add(q)
        break
    off = (lens.get("nets") or {}).get("official") or []
    if off:
        by_fn = {}
        for r in pool:
            if r[I["FN"]]:
                by_fn.setdefault(r[I["FN"]].lower(), r)
        r = by_fn.get((off[0].get("fn") or "").lower())
        dbs = dbs_of(r) if r else []
        db = next((d for d in INTL_DBS + CN_DBS if d in dbs), None)
        if db:
            q = "db=%s" % db
            if q not in seen:
                links.append({"label": "%s 生态" % db, "q": q})
    return links


def market_scope(lens):
    """大盘「核对范围」句（2026-12-05 七轮，程序派生——编辑零手写，渲染层接在大盘文字最末）：
    动手条目的责任核对——错报「没事」比不报更糟，GitHub 通告的覆盖边界与站内未收录官方仓的库
    必须随大盘一起出现。底稿无 events（旧 lens 文件）返回空串，由 slim_gate 另行拦截。"""
    ev = (lens or {}).get("events") or {}
    if "off_missing" not in ev:
        return ""
    miss = ev.get("off_missing") or []
    tail = ("；%s 站里没收录官方仓，不在核对范围内" % "、".join(miss)) if miss else ""
    return "核对范围：安全通告只核了 GitHub 上披露的，厂商自己渠道发布的公告不在内" + tail + "。"


def snap_minus(snap, days):
    d = date(int(snap[:4]), int(snap[4:6]), int(snap[6:8])) - timedelta(days=days)
    return d.isoformat()


def load_pool():
    src = (ROOT / "data" / "pool.js").read_text(encoding="utf-8")
    i = src.index("window.POOL=")
    meta = json.loads(src[len("window.META="):i].strip().rstrip(";"))
    pool = json.loads(src[i + len("window.POOL="):].strip().rstrip(";"))
    return meta, pool


def load_weekly():
    if not WEEKLY_JS.exists():
        return {}
    out = {}
    for m in re.finditer(r"WEEKLY\[(\d+)\] = (\{.*\});\n", WEEKLY_JS.read_text(encoding="utf-8")):
        out[int(m.group(1))] = json.loads(m.group(2))
    return out


def save_weekly(no, rec):
    line = json.dumps(rec, ensure_ascii=False, separators=(",", ":"))
    block = f"/* 第 {no} 期 · {rec['date']} · 冻结于快照 {rec['snap']} */\nWEEKLY[{no}] = {line};\n"
    if WEEKLY_JS.exists():
        txt = WEEKLY_JS.read_text(encoding="utf-8")
        pat = re.compile(rf"/\* 第 {no} 期 .*?\*/\nWEEKLY\[{no}\] = \{{.*\}};\n")
        if pat.search(txt):
            txt = pat.sub(lambda _: block, txt)
        else:
            txt = txt.rstrip("\n") + "\n" + block
    else:
        txt = "window.WEEKLY = window.WEEKLY || {};\n" + block
    WEEKLY_JS.write_text(txt, encoding="utf-8", newline="\n")


SLIM_NO = 9          # 精简纪律自第 9 期起（1-8 期为已发刊冻结文本，不追溯）
SLIM_BAN = ("为什么本期选它", "为什么登上", "为什么选它", "保底席位", "冷却名单", "类别轮盘")
TWO_COL_NO = 10      # 两栏制自第 10 期起（2026-12-04 用户裁定 D1：1-9 期不追溯）


def slim_gate(no, draft, rows, lens=None):
    """精简+两栏+大盘闸门（程序兜底，违反即拒冻）。
    精简（2026-12-02）：深读 ≤2 段、禁选题流程话、导读无「规模」行。
    两栏（2026-12-04 D2/D3/D6，第 10 期起）：按适用库自动判栏（含国产库→国产栏，
    跨中外也归国产栏；纯国际库→国际栏；未归属拒入）。
    两席（2026-12-05 用户令「只要保留两个项目介绍」）：深读恰好两篇=国际栏+国产栏各一（≠2 拒冻；
    三席制 1-9 期不追溯）。两栏各 ≥1 与席位闸叠加=每栏恰好一篇。
    大盘（2026-12-04 P4，第 10 期起；12-05 七轮改骨架）：主编按废除（草稿不得带 lede）；草稿 lens 字段
    必填（本周大盘文字，目标 ~300 字 ≤400，骨架=「一句话+动手/留意/知道」——事件在前、星数在后，
    行业分析专家口吻、平实词汇、股票分析术语全禁）；文字须点名 ≥2 个本期周数据项目、无判断腔词
    与股票术语、**安全事件不可漏**（本周有项目新披露安全通告时须点名 ≥min(3, 个数) 个）、数字全部
    出自 weekly_lens 底稿槽位（手打数字拒冻；events 里的版本号/日期数字段也算槽位）；mp.digest 必填 ≤120。
    八轮（2026-12-05 用户令「本周大盘能不能更加吸引人」）：条目段（「· 」起头的清单行）只能跟在
    动手/留意/知道 段后（孤儿条目拒冻），条目行不计入 400 字篇幅（另设 ≤LENS_ITEMS_MAX 行、单行
    ≤LENS_ITEM_LEN 字）；**定级闸**（SEV_BAN：不得给新通告写高危/严重——数据里没有新通告本身的级别）。
    sec 字段不动（仍是席别/主题标签，含 ai 保底）；栏别由数据判定，草稿无需标注。
    rows=周数据行（weekly_stats 产或 legacy pool.js 行），按 fn 查 dbs/项目名。
    lens=weekly_lens.py 产的 lens_<no>.json（第 10 期起必传，由 weekly_freeze 载入）。"""
    if no < SLIM_NO:
        return
    for lab, _ in draft.get("lede") or []:
        if lab == "规模":
            sys.exit(f"精简拦截：第 {no} 期导读有「规模」行（收录数不再进导读）")
    for a in draft.get("deep") or []:
        body = a.get("body") or []
        if len(body) > 2:
            sys.exit(f"精简拦截：{a.get('fn')} 深读 {len(body)} 段，应 ≤2 段（是什么+适合谁/风险）")
        for p in body:
            hit = next((b for b in SLIM_BAN if b in p), None)
            if hit:
                sys.exit(f"精简拦截：{a.get('fn')} 正文含选题流程话「{hit}」")
    if no < TWO_COL_NO:
        return
    n_deep = len(draft.get("deep") or [])
    if n_deep != 2:
        sys.exit(f"两栏拦截：第 {no} 期深读 {n_deep} 篇——第 10 期起恰好两席（国际栏一篇+国产栏一篇，"
                 "2026-12-05 用户裁定「只要保留两个项目介绍」；三席制 1-9 期不追溯）")
    by_fn = {}
    for r in rows:
        if r[I["FN"]]:
            by_fn.setdefault(r[I["FN"]].lower(), r)
    sides = []
    for a in draft.get("deep") or []:
        fn = a.get("fn") or ""
        r = by_fn.get(fn.lower())
        if r is None:
            sys.exit(f"两栏拦截：{fn} 不在本期周数据行（fn 拼写或未入池）")
        side = side_kind(dbs_of(r))
        if side == "未归属":
            sys.exit(f"两栏拦截：{fn} 适用库不在 17 库口径（dbs={dbs_of(r)}），未归属项目不进两栏深读（D6）")
        sides.append("cn" if side == "国产" else "intl")
    if "intl" not in sides:
        sys.exit(f"两栏拦截：第 {no} 期深读缺国际栏（≥1 篇纯国际适用库项目，D2）")
    if "cn" not in sides:
        sys.exit(f"两栏拦截：第 {no} 期深读缺国产栏（≥1 篇含国产库项目，跨中外项目也归国产栏，D2/D3）")
    # ---- 大盘闸（P4，2026-12-04，第 10 期起）----
    if draft.get("lede"):
        sys.exit(f"大盘拦截：第 {no} 期起废除主编按，草稿不得再写 lede 字段")
    if not lens:
        sys.exit(f"大盘拦截：缺 lens 底稿——先跑 weekly_lens.py --no {no}，再经 weekly_freeze.py 冻结（数字走槽位）")
    if not (lens.get("events") or {}):
        sys.exit(f"大盘拦截：lens 底稿缺 events 事件槽（新通告/官方发版/停维归档）——重跑 "
                 f"weekly_lens.py --no {no}（12-05 七轮起大盘以事件打底）")
    text = lens_norm(draft.get("lens") or "")
    if not text:
        sys.exit("大盘拦截：草稿缺 lens 字段（本周大盘文字——编辑写判断，数字须出自 weekly_lens 槽位；"
                 "分段用空行/换行，渲染保留分段）")
    # 八轮：条目行（「· 」清单）不计入篇幅——清单一点一行、只扫不读，与正文不是一种读法；
    # 正文（不含条目）仍 ≤ MARKET_MAX，条目另设行数与单行长度上限
    parent, items, n_prose = None, [], 0
    for p in text.split("\n\n"):
        it = lens_item(p)
        if it is None:
            parent = lens_label(p)[0]
            n_prose += len(p) + 2
            continue
        if parent not in LENS_ITEM_PARENTS:
            sys.exit("大盘拦截：条目段（以「·」起头的清单行）只能跟在 动手/留意/知道 段后面"
                     "——条目归上一个带段标的段渲染；一句话不挂清单，条目前面不能是普通段落")
        items.append(it)
    if n_prose - 2 > MARKET_MAX:
        sys.exit(f"大盘拦截：本周大盘正文 {n_prose - 2} 字 > {MARKET_MAX}（目标 ~300 字，骨架四段："
                 f"一句话/动手/留意/知道；「· 」条目行不计入）")
    if len(items) > LENS_ITEMS_MAX:
        sys.exit(f"大盘拦截：条目 {len(items)} 行 > {LENS_ITEMS_MAX}（清单只扫不读，一点一行、挑要紧的）")
    long_it = next((x for x in items if len(x) > LENS_ITEM_LEN), None)
    if long_it:
        sys.exit(f"大盘拦截：条目「{long_it[:LENS_ITEM_LEN]}…」{len(long_it)} 字 > {LENS_ITEM_LEN}"
                 f"（一点一行写短：项目名+一句简介；写不下就拆行）")
    m_sev = SEV_BAN.search(text)
    if m_sev:
        sys.exit(f"大盘拦截：本周大盘给新通告定了级别「{m_sev.group(0)}」——数据里没有新通告本身的级别"
                 "（底稿 sev 是项目史上最严重的一条），大盘只写「新披露安全通告」（12-05 八轮；"
                 "GitHub 实测第 9 期窗口 rqlite 新通告为中危、crate 为低危）")
    names = _market_names(text, rows)
    if len(names) < 2:
        sys.exit("大盘拦截：本周大盘须点名 ≥2 个具体项目或数据库（项目限本期周数据行，库限 17 库口径"
                 "含 PG/达梦 简写）——风格令（12-05 七轮）：骨架=一句话+动手/留意/知道，事件在前；"
                 "动手条目点名出通告的项目，留意条目点名发版的项目")
    for w in JUDGE_BAN:
        if w in text:
            sys.exit(f"大盘拦截：本周大盘含判断腔「{w}」——只用中性词描述已发生的变化（用户裁定）；"
                     "行动提示写成「谁+做什么+依据的事件」（如：在用 X 的，核对补丁版本），不用「该/建议」")
    for w in PERSONA_BAN:
        if w in text:
            sys.exit(f"大盘拦截：本周大盘含股票分析术语「{w}」——大盘不用股市行话"
                     "（12-05 用户令），改平实说法：涨/降温/升温/持平/回落/退潮")
    sec = (lens.get("events") or {}).get("sec") or []
    if sec:
        named = [s for s in sec if s.get("fn") in names]
        need = min(EVENT_MIN_NAMED, len(sec))
        if len(named) < need:
            head = "、".join(s["fn"] for s in sec[:3])
            sys.exit(f"大盘拦截：本周 {len(sec)} 个项目新披露安全通告（{head}…），大盘只点名 "
                     f"{len(named)} 个（须 ≥{need}）——读者要知道干啥，安全事件不可漏写进「动手」段"
                     "（12-05 七轮用户令）")
    bad = [(s, v) for s, v in _market_numbers(text) if v not in _lens_numset(lens)]
    if bad:
        detail = "、".join(f"「{s}」" for s, _ in bad[:5])
        sys.exit(f"大盘拦截：手打数字 {detail} 不在 lens 底稿槽位——大盘数字只来自 weekly_lens.py（对账不过拒冻）")
    dg = (draft.get("mp") or {}).get("digest") or ""
    dg = str(dg).strip()
    if not dg:
        sys.exit(f"大盘拦截：第 {no} 期起 mp.digest 必填（主编按已废，公众号摘要不再回退导读派生）")
    if len(dg) > 120:
        sys.exit(f"大盘拦截：mp.digest {len(dg)} 字 > 120")


# ---------- 当期数据统计（镜像 index.html 旧口径） ----------
def stats(meta, pool):
    cut7 = snap_minus(meta["snap"], 7)
    new_cut = snap_minus(meta["snap"], 45)
    tools = set(meta["catOrder"][:TOOL_HEAD])
    cn = set(meta["dbOrder"][CN_AT:])

    sec_e = [r for r in pool if r[I["SL"]] and r[I["SL"]] >= cut7
             and r[I["SW"]] in ("critical", "high")]
    sec_e.sort(key=lambda r: -r[I["ST"]])
    rel_e = [r for r in pool if r[I["RP"]] and r[I["RP"]] >= cut7 and r[I["RV"]]]
    rel_e.sort(key=lambda r: (-(r[I["O"]] or 0), -r[I["ST"]]))
    topg = [r for r in pool if (r[I["G7"]] or 0) > 0]
    topg.sort(key=lambda r: (-(r[I["G7"]] or 0), -r[I["ST"]]))
    topg_cn = [r for r in topg if side_kind(dbs_of(r)) == "国产"]
    news = [r for r in pool if not isna(r) and r[I["CAT"]] in tools and (r[I["CR"]] or "") >= new_cut]
    news.sort(key=lambda r: -r[I["ST"]])
    stales = [r for r in pool if not isna(r) and r[I["CAT"]] in tools
              and (((r[I["ST"]] or 0) >= 1000 and r[I["C90"]] == 0) or r[I["ARC"]])]
    stales.sort(key=lambda r: -r[I["ST"]])
    ai_n = sum(1 for r in pool if r[I["AIK"]])
    ai_mcp = sum(1 for r in pool if r[I["AIK"]] and "mcp" in r[I["AIK"]].split(","))
    stale_n = len(stales)
    return dict(cut7=cut7, new_cut=new_cut, cn=cn, tools=tools, sec=sec_e, rel=rel_e,
                topg=topg, topg_cn=topg_cn, news=news, stales=stales,
                ai_n=ai_n, ai_mcp=ai_mcp, stale_n=stale_n)


# ---------- 记录组装 ----------
def sev_chip(sw):
    return f'<span class="sev">{SEV_CN.get(sw, sw)}</span>'


def build_record(no, pub_date, draft, meta, pool, st, lens=None):
    cn = st["cn"]
    by_fn = {r[I["FN"]]: r for r in pool}
    short = lambda fn: fn.split("/")[-1]

    deep = []
    for a in draft["deep"]:
        r = by_fn.get(a["fn"])
        panel = []
        col = sub = ""
        if r:
            g7 = r[I["G7"]]
            panel = [["Star", fmtk(r[I["ST"]])],
                     ["本周增星", ("+" + str(g7)) if (g7 or 0) > 0 else "—"],
                     ["7天提交", "—" if r[I["C7"]] is None else str(r[I["C7"]])],
                     ["90天提交", "—" if r[I["C90"]] is None else str(r[I["C90"]])],
                     ["贡献者", "—" if r[I["CT"]] is None else fmtk(r[I["CT"]])],
                     ["最新发版", r[I["RV"]] or "—"],
                     ["许可证", r[I["LIC"]] or "—"],
                     ["活跃度", f"{act(r)}/100"]]
            kind = side_kind(dbs_of(r))                      # 两栏章（2026-12-04）：渲染分组用；
            col = {"国产": "cn", "国际": "intl"}.get(kind, "")  # 第 10 期起 slim_gate 保证非空
            sub = side_sub(dbs_of(r))
        deep.append({**a, "col": col, "sub": sub, "panel": panel})

    # 导读（主编按）三行：第 10 期起废除（2026-12-04 用户令）——草稿带 lede 会被 slim_gate 拒；
    # 1-9 期保留原行为（草稿优先，缺则模板自动生成）以保历史回放兼容。
    total = meta.get("total") or len(pool)
    if draft.get("lede"):
        lede = draft["lede"]
    elif no < TWO_COL_NO:
        t1, t2 = st["topg"][0], (st["topg"][1] if len(st["topg"]) > 1 else None)
        lead_html = (f'本周增速冠军 <a href="#" class="jump" data-fn="{t1[I["FN"]]}">{short(t1[I["FN"]])}</a>'
                     f'（周 +{t1[I["G7"]]}★）'
                     + (f'，次席 <a href="#" class="jump" data-fn="{t2[I["FN"]]}">{short(t2[I["FN"]])}</a>（+{t2[I["G7"]]}★）' if t2 else "")
                     + "领跑全站")
        sec_top = st["sec"][0] if st["sec"] else None
        risk_html = (f'近 7 天<b>新披露</b>高危通告 {len(st["sec"])} 起'
                     + (f'，{short(sec_top[I["FN"]])} 影响最大' if sec_top else "")
                     + f'；{st["stale_n"]:,} 个千星级工具停维或归档')
        lede = [["亮点", lead_html], ["风险", risk_html]]
    else:
        lede = []

    # 速览四卡（轮换：单期全站+官方优先；双期国产榜+内核优先）
    gain_list = st["topg"] if no % 2 == 1 else st["topg_cn"]
    gain_hint = ("本周 · 全站总榜" if no % 2 == 1 else "本周 · 国产榜") \
                + f" · 基线 {meta['growthBase'][4:]}→{meta['snap'][4:]}"
    rel_list = st["rel"]
    if no % 2 == 0:
        rel_list = sorted(rel_list, key=lambda r: (0 if r[I["CAT"]] == "内核/引擎" else 1,
                                                   -(r[I["O"]] or 0), -r[I["ST"]]))
    rel_hint = "近 7 天发版 · 官方优先" if no % 2 == 1 else "近 7 天发版 · 内核优先"

    def rel_meta(r):
        off = '<span class="tag off">官方</span> ' if r[I["O"]] else ""
        return f'{off}{str(r[I["RV"]])[:18]} <span class="muted">· {r[I["RP"]]}</span> · ★{fmtk(r[I["ST"]])}'

    risk_rows = ([{"fn": r[I["FN"]], "chip": sev_chip(r[I["SW"]]),
                   "meta": f'{r[I["SL"]]} 新披露 · ★{fmtk(r[I["ST"]])}'} for r in st["sec"][:3]]
                 + [{"fn": r[I["FN"]],
                     "chip": f'<span class="bdg arc">归档</span>' if r[I["ARC"]] else '<span class="bdg stale">停维</span>',
                     "meta": f'{"已标记归档" if r[I["ARC"]] else "90 天零提交"} · ★{fmtk(r[I["ST"]])}'} for r in st["stales"][:3]])
    glance = {
        "risk": {"hint": f"本周新披露 {len(st['sec'])} 起 · 停维/归档 {st['stale_n']}", "rows": risk_rows[:6]},
        "rel": {"hint": rel_hint,
                "rows": [{"fn": r[I["FN"]], "meta": rel_meta(r)} for r in rel_list[:5]]},
        "gain": {"hint": gain_hint,
                 "rows": [{"fn": r[I["FN"]], "meta": f'<span class="g7">+{r[I["G7"]]}</span> · ★{fmtk(r[I["ST"]])}'}
                          for r in gain_list[:3]]},
        "newb": {"hint": "创建 ≤45 天 · 已归属",
                 "rows": [{"fn": r[I["FN"]],
                           "meta": f'★{fmtk(r[I["ST"]])} · <span class="tag gray">{r[I["CAT"]]}</span> · {r[I["CR"]]}'
                           } for r in st["news"][:3]]},
    }

    # 一句话情报 3 条（项目级；站内统计行不产——速览卡 hint 已有，2026-12-02 精简令）
    g1 = st["topg"][0] if st["topg"] else None
    kernel = next((r for r in st["rel"] if r[I["CAT"]] == "内核/引擎" and r[I["O"]]), None)
    arc = sorted([r for r in pool if r[I["ARC"]]], key=lambda r: -r[I["ST"]])
    arc1 = arc[0] if arc else None
    lines = []
    if g1:
        lines.append(f'<code>{g1[I["FN"]]}</code> 本周 <b class="g7">+{g1[I["G7"]]}</b> 星，'
                     f'全站第一（现 ★{fmtk(g1[I["ST"]])}）')
    if kernel:
        lines.append(f'内核发版：<code>{kernel[I["FN"]]}</code> 发布 <b>{kernel[I["RV"]]}</b>（{kernel[I["RP"]]}）')
    if arc1:
        lines.append(f'<code>{arc1[I["FN"]]}</code>（★{fmtk(arc1[I["ST"]])}）已标记归档，选型避开')

    theme = draft.get("theme") or {"cat": WHEEL[(no - 2) % len(WHEEL)], "side": "intl" if no % 2 == 1 else "cn"}
    rec = {
        "no": no, "date": pub_date,
        "snap": meta["snap"], "built": meta.get("built", "?"),
        "growthBase": meta.get("growthBase", "?"), "g7cov": meta.get("g7cov", 0),
        "total": total, "theme": theme, "lede": lede, "deep": deep,
        "glance": glance, "onelines": lines,
    }
    if no >= TWO_COL_NO:
        # 本周大盘（P4/P5）：文字=草稿 lens 字段（文字闸+事件闸+槽位对账已过；lens_norm 统一分段）；
        # 免责口径句、核对范围句与直筛链接程序盖戳——文案住代码，不许哪期手改。
        rec["lens"] = {"text": lens_norm(draft.get("lens") or ""), "disc": MARKET_DISC,
                       "scope": market_scope(lens), "links": market_links(lens, pool)}
    return rec


# ---------- 校验（防撞车 / 保底 / sanity） ----------
def check(no, rec, weekly):
    warns = []
    try:
        cur = date.fromisoformat(rec["date"])
    except ValueError:
        cur = ANCHOR + timedelta(days=7 * (no - 1))
    fns = [d["fn"] for d in rec["deep"]]
    if len(set(fns)) != len(fns):
        warns.append("本期深读出现重复项目")
    for n, r in weekly.items():
        if n == no:
            continue
        try:
            other = date.fromisoformat(r["date"])
        except ValueError:
            continue
        if abs((other - cur).days) < 90:
            for d in r.get("deep", []):
                if d["fn"] in fns:
                    warns.append(f"冷却违规：{d['fn']} 与第 {n} 期（{r['date']}）间隔不足 90 天")
    window = [n for n in range(max(1, no - 3), no + 1)]
    if not any(d.get("sec") == "ai"
               for n in window for d in (weekly.get(n, {}).get("deep", []) if n != no else rec["deep"])):
        warns.append(f"AI 保底：第 {window[0]}–{no} 期均无 AI×数据库 深读，本期应补 1 篇"
                     "（两席制=两席之一换入 AI 项目，或人工分诊记录豁免——2026-12-05）")
    prev = weekly.get(max([n for n in weekly if n < no], default=0), None) if weekly else None
    if prev and prev.get("total") and rec["total"]:
        drift = abs(rec["total"] - prev["total"]) / prev["total"]
        if drift > 0.05:
            warns.append(f"sanity：收录总数较上期变动 {drift:.1%}（{prev['total']} → {rec['total']}），确认快照无误")
    return warns


# ---------- 选题日历 ----------
def plan(no, meta, pool, st, weekly):
    pub = ANCHOR + timedelta(days=7 * (no - 1))
    cat = WHEEL[(no - 2) % len(WHEEL)]
    side = "intl" if no % 2 == 1 else "cn"
    side_dbs = set(meta["dbOrder"][:CN_AT]) if side == "intl" else set(meta["dbOrder"][CN_AT:])
    cand = sorted([r for r in pool if r[I["CAT"]] == cat and not isna(r)],
                  key=lambda r: (-(r[I["G7"]] or 0), -r[I["ST"]]))[:3]
    side_cand = sorted([r for r in pool if set(dbs_of(r)) & side_dbs],
                       key=lambda r: (-(r[I["G7"]] or 0), -r[I["ST"]]))[:3]
    ev = []
    if st["stales"]:
        r = st["stales"][0]
        ev.append(f"①千星停维/归档：{r[I['FN']]}（★{fmtk(r[I['ST']])}）")
    off_rel = [r for r in st["rel"] if r[I["O"]]]
    if off_rel:
        r = off_rel[0]
        ev.append(f"②官方发版：{r[I['FN']]} {r[I['RV']]}")
    crit = [r for r in st["sec"] if r[I["SW"]] == "critical"]
    if crit:
        ev.append(f"③critical 新披露：{crit[0][I['FN']]}")
    big = [r for r in st["topg"] if (r[I["G7"]] or 0) >= 500]
    if big:
        ev.append(f"④增星≥500：{big[0][I['FN']]}（+{big[0][I['G7']]}）")
    window = [n for n in range(max(1, no - 3), no + 1)]
    has_ai = any(d.get("sec") == "ai" for n in window if n != no
                 for d in weekly.get(n, {}).get("deep", []))
    cooldown = []
    for n, r in sorted(weekly.items()):
        try:
            d0 = date.fromisoformat(r["date"])
        except ValueError:
            continue
        if abs((d0 - pub).days) < 90:
            cooldown += [f"{d['fn']}（第 {n} 期）" for d in r.get("deep", [])]
    print(f"━━ 第 {no} 期 选题日历 · 预计 {pub.isoformat()}（周{'一二三四五六日'[pub.weekday()]}）")
    print(f"类别席（轮盘 {(no - 2) % len(WHEEL) + 1}/{len(WHEEL)}）：{cat}")
    print("  候选（按本周增星）：" + ("、".join(f"{r[I['FN']]} ★{fmtk(r[I['ST']])}" for r in cand) or "无候选！"))
    print(f"板块席（硬配额，主打 {'国产' if side == 'cn' else '国际'}）："
          + ("、".join(f"{r[I['FN']]} ★{fmtk(r[I['ST']])}" for r in side_cand) or "无候选！"))
    if no >= TWO_COL_NO:
        print(f"  两栏两席制（第 {TWO_COL_NO} 期起，2026-12-05 用户裁定）：深读恰好两篇=国际栏一篇+国产栏一篇"
              "（「只要保留两个项目介绍」）——栏别按适用库自动判定（含国产库→国产栏，跨中外项目也归国产栏；"
              "未归属不进两栏），草稿无需标注；候选看 weekly_stats 摘要「国际栏候选/国产栏候选」；"
              "篇数 ≠2 或缺栏即拒冻")
        print(f"  大盘制（第 {TWO_COL_NO} 期起；12-05 七轮骨架/八轮吸睛）：草稿另写 lens 字段（本周大盘 ~300 字 ≤400，"
              "骨架=「一句话：/动手：/留意：/知道：」四段，事件在前、星数在后——动手=谁+做什么+依据的"
              "通告，留意=官方发版与新冒头的东西，知道=趋势背景；动手/留意可挂条目（以「· 」起头的行，"
              "一点一行：项目名+一句简介，读者一眼找到自己在用的）；点名 ≥2 个项目或 17 库名；本周有新披露"
              "通告的项目必须点名 ≥3 个（事件不可漏闸）；不得给新通告定级（高危/严重——数据里没有新通告"
              "本身的级别）；判断腔与股票术语照禁；数字只出自 weekly_lens 槽位（含 events 版本号/日期），"
              "手打拒冻；分段用空行，渲染保留分段；「核对范围」句程序派生不必写）与 mp.digest（必填 ≤120）；"
              "lede 不得再写（主编按已废）")
    print("事件席（四级优先序，全落空回落类别席候选第一名）：")
    for e in ev or ["  本周无显著信号 → 回落类别席"]:
        print(f"  {e}")
    print(f"AI 保底：{'近 3 期已有 AI 深读，本期无需保底' if has_ai else '近 3 期无 AI 深读，本期事件/板块席应给 AI 1 篇'}")
    print(f"冷却名单（90 天内已写，勿重复）：{('、'.join(cooldown) or '无')}")
    rot = "增星榜=全站总榜 · 版本动态=官方优先全类别" if no % 2 == 1 else "增星榜=国产榜 · 版本动态=内核优先"
    print(f"速览轮换：{rot}")
    seats = "两席（国际栏+国产栏各一篇）" if no >= TWO_COL_NO else "三席各 ≥1 篇"
    print(f"流程：写 weekly/issues/issue-{no:03d}.json（深读{seats}，深读两段制、字段同 issue-009）"
          f" → python build/freeze_issue.py --freeze {no} --date {pub.isoformat()}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", type=int, metavar="N", help="第 N 期选题日历")
    ap.add_argument("--freeze", type=int, metavar="N", help="冻结第 N 期")
    ap.add_argument("--date", help="覆盖发刊日期（默认锚点+7×(N-1)）")
    args = ap.parse_args()
    if not args.plan and not args.freeze:
        ap.print_help()
        sys.exit(1)
    meta, pool = load_pool()
    weekly = load_weekly()
    if args.plan:
        plan(args.plan, meta, pool, stats(meta, pool), weekly)
        return
    no = args.freeze
    pub = args.date or (ANCHOR + timedelta(days=7 * (no - 1))).isoformat()
    draft_path = DRAFTS / f"issue-{no:03d}.json"
    if not draft_path.exists():
        sys.exit(f"草稿不存在：{draft_path}（先按 --plan {no} 的日历写稿）")
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    if draft.get("no", no) != no:
        sys.exit(f"草稿期号 {draft.get('no')} 与 --freeze {no} 不一致")
    slim_gate(no, draft, pool)
    rec = build_record(no, pub, draft, meta, pool, stats(meta, pool))
    if not rec["total"]:
        sys.exit("sanity 拦截：收录总数为 0，pool.js 疑似异常，已拒绝写入")
    save_weekly(no, rec)
    print(f"✓ 第 {no} 期已冻结 → data/weekly.js（快照 {rec['snap']}，幂等可重跑覆盖）")
    for w in check(no, rec, load_weekly()):
        print(f"⚠ {w}")


if __name__ == "__main__":
    main()
