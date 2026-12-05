# -*- coding: utf-8 -*-
"""side_selftest.py — 两栏判定/配额闸/大盘闸专项自测（P1/P2/P4，2026-12-04 落地）。

用法（dbhub_page 仓根）:
  python -I build/weekly/side_selftest.py

六组断言：
  ① 纯函数规则：用户裁定原文语义的边界用例（含 17 库外/空值/空串）
  ② 口径一致性：pool.js dbOrder、weekly_stats.DB_ORDER 与 freeze_issue.INTL_DBS/CN_DBS 逐位一致
  ③ 全站对账：站内卡片宇宙基准 11,946 → 国产 2,001 / 国际 9,945 / 跨中外 934（2026-12-04 探针实测）
  ④ 代表项目：dbeaver=国产·兼容、tikv=国产·专属、pingcap/tidb=国产·兼容、rqlite=国际
  ⑤ slim_gate 两栏配额+两席闸（合成夹具红盒）：两席放行/三席与单席拒冻/缺栏/sec 对账/未归属/
    大小写/精简闸不回退（两席制=2026-12-05 用户裁定「只要保留两个项目介绍」，恰国际+国产各一篇）
  ⑥ slim_gate 大盘闸（P4；2026-12-04 返工扩容 + 12-05 六轮口吻定稿 + 12-05 七轮骨架改判）：lens 底稿在位/
    文字必填/点名 ≥2（项目或 17 库名）/判断腔词/股票分析术语（回撤/放量/假摔/横盘/量能/赛道/题材/筹码…
    ——12-05 用户令全禁，平实词汇）/手打数字槽位对账/篇幅 ≤400/digest 必填 ≤120/主编按废除（lede 拒入）；
    七轮（用户令「读者看完要知道干啥」，骨架=一句话+动手/留意/知道）：底稿缺 events 拒冻、**安全事件不可漏**
    （本周有项目新披露安全通告须点名 ≥min(3, 个数)）、版本号/日期数字段入槽位（v1.2.37 / 11-30）、
    核对范围句程序派生、lens_label 段标切分

基准漂移处理：③ 的计数断言若失败，先分辨是「规则回归」还是「宇宙变化」（站点重部署增删卡片）——
用 $TEMP 探针重跑一遍 wk_side_split.py 确认后，再改本文件的基准常数（规则回归则修代码不许改基准）。
"""
import glob
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))           # build/ 供 freeze_issue
sys.path.insert(0, HERE)                              # 供 weekly_stats
import freeze_issue as FZ
import weekly_stats as WS

SITE = r"C:\Users\qifang.zhou\OneDrive\桌面\tmp\dbhub_collect\项目卡片\site\data"
BASE_N, BASE_CN, BASE_INTL, BASE_BOTH = 11946, 2001, 9945, 934   # 2026-12-04 探针基准

_n = 0


def ok(cond, msg):
    global _n
    assert cond, "FAIL: " + msg
    _n += 1
    print("[PASS]", msg)


# ① 纯函数规则
CASES = [
    (["PostgreSQL"], "国际", ""),
    (["SQLite"], "国际", ""),
    (["TiDB"], "国产", "国产库专属"),
    (["MySQL", "TiDB"], "国产", "兼容国际库"),   # 用户裁定：两者都含 → 国产
    (["TiDB", ""], "国产", "国产库专属"),         # 空串混入防护
    ([], "未归属", ""),
    (None, "未归属", ""),
    ([""], "未归属", ""),
    (["Apache Doris"], "未归属", ""),            # 17 库外（out_of_scope_dbs 口径）
]
for dbs, kind, sub in CASES:
    ok(FZ.side_kind(dbs) == kind, "side_kind(%r) = %s" % (dbs, kind))
    ok(FZ.side_sub(dbs) == sub, "side_sub(%r) = %s" % (dbs, sub or "空"))

# ② 口径一致性（三处同源，防漂移）
meta, _pool = FZ.load_pool()
ok(tuple(meta["dbOrder"][:FZ.CN_AT]) == FZ.INTL_DBS, "pool.js dbOrder 前 7 = INTL_DBS")
ok(tuple(meta["dbOrder"][FZ.CN_AT:]) == FZ.CN_DBS, "pool.js dbOrder 后 10 = CN_DBS")
ok(tuple(WS.DB_ORDER[:FZ.CN_AT]) == FZ.INTL_DBS, "weekly_stats.DB_ORDER 前 7 = INTL_DBS")
ok(tuple(WS.DB_ORDER[FZ.CN_AT:]) == FZ.CN_DBS, "weekly_stats.DB_ORDER 后 10 = CN_DBS")

# ③ 全站对账（真实卡片宇宙上过判定函数）
cards = {}
for f in glob.glob(os.path.join(SITE, "all-*.json")):
    for it in json.load(io.open(f, encoding="utf-8"))["items"]:
        cards[it["fn"]] = it
cn = intl = unattr = both = 0
for c in cards.values():
    k = FZ.side_kind(c.get("dbs"))
    if k == "国产":
        cn += 1
        if FZ.side_sub(c.get("dbs")) == "兼容国际库":
            both += 1
    elif k == "国际":
        intl += 1
    else:
        unattr += 1
ok(len(cards) == BASE_N, "站内宇宙卡片 %d = 基准 %d" % (len(cards), BASE_N))
ok(cn == BASE_CN, "国产栏 %d = 基准 %d（含跨中外 %d）" % (cn, BASE_CN, both))
ok(intl == BASE_INTL, "国际栏 %d = 基准 %d" % (intl, BASE_INTL))
ok(both == BASE_BOTH, "跨中外（兼容国际库）%d = 基准 %d" % (both, BASE_BOTH))
ok(unattr == 0, "未归属 %d = 0（站内卡片均 17 库归属）" % unattr)
ok(cn + intl == len(cards), "国产+国际 = 全站（判定无遗漏）")

# ④ 代表项目判对
REPS = [
    ("dbeaver/dbeaver", "国产", "兼容国际库"),
    ("tikv/tikv", "国产", "国产库专属"),
    ("pingcap/tidb", "国产", "兼容国际库"),
    ("rqlite/rqlite", "国际", ""),
]
for fn, kind, sub in REPS:
    c = cards.get(fn)
    ok(c is not None, "代表项目 %s 在站内宇宙" % fn)
    ok(FZ.side_kind(c["dbs"]) == kind and FZ.side_sub(c["dbs"]) == sub,
       "%s → %s·%s" % (fn, kind, sub or "—"))

# ⑤ slim_gate 两栏配额+两席闸（P2 + 2026-12-05 两席制，合成夹具红盒；不碰真实草稿与冻结档）
def _row(fn, dbs):
    r = [None] * 32
    r[FZ.I["FN"]] = fn
    r[FZ.I["DB"]] = (dbs or [""])[0]
    r[FZ.I["DBS"]] = dbs
    return r


ROWS = [_row("a/pg", ["PostgreSQL"]), _row("b/tikv", ["TiDB"]),
        _row("c/mix", ["MySQL", "TiDB"]), _row("e/orphan", ["Apache Doris"])]

# 大盘闸夹具（组⑤⑥共用）：合成 lens 底稿（数字叶）+ 默认合格大盘文字
LENS = {
    "asof": {"no": 10, "snap": "20261201", "snaps": ["20261110", "20261117", "20261124", "20261201"]},
    "market": [{"snap": "20261201", "tot": 1000, "ex": 900, "breadth": 50,
                "top1": {"fn": "a/pg", "g7": 100}}],
    "ai": [{"snap": "20261201", "tot": 300, "top1_fn": "b/tikv", "ex": 200}],
    "nets": {"streak": {"weeks": ["20261117", "20261124", "20261201"], "n": 5,
                        "by_cat": {"监控": 5},
                        "top": [{"fn": "a/pg", "cat": "监控", "g7": 100, "st": 1000}]},
             "official": [{"fn": "b/tikv", "g7": 60, "prev": 50, "cat": "监控", "st": 2000}],
             "newblood": {"n": 1, "headline": [], "batch_groups": [], "noise_n": 0,
                          "first_star_by_cat": {}},
             "surprise": [{"kind": "类", "name": "监控", "tot_ratio": 1.83,
                           "ex_ratio": 1.2, "snap": "20261201"}]},
    "events": {"sec": [], "off_missing": []},      # 七轮事件槽：本底座「本周无新披露通告」（事件闸空转）
}
MKT_OK = "本周大盘共涨 1,000 星，50 个项目有增长；连涨名单里 a/pg 与 b/tikv 连续三周上榜。"


def _gate(no, deeps, lens_text=MKT_OK, digest="数据库工具圈本周动向速览。", lede=None, lens=LENS):
    """返回 None=放行，否则返回拦截消息。第 10 期起默认带合格大盘文字+digest（组⑥用参数打红）。"""
    d = {"no": no, "deep": deeps, "mp": {"digest": digest}}
    if lens_text is not None:
        d["lens"] = lens_text
    if lede is not None:
        d["lede"] = lede
    try:
        FZ.slim_gate(no, d, ROWS, lens)
    except SystemExit as e:
        return str(e)
    return None


D = lambda fn, body=None: {"fn": fn, "sec": "intl", "body": body or []}   # sec 为席别标签，两栏闸不看它

ok(_gate(9, [D("a/pg"), D("a/pg"), D("a/pg")]) is None,
   "第 9 期三席全国际放行（两栏/两席制不追溯，D1）")
ok(_gate(10, [D("a/pg"), D("c/mix")]) is None,
   "第 10 期 1 国际 + 1 国产放行（两席制，跨中外 c/mix 自动归国产栏，无需草稿标注）")
_g = _gate(10, [D("a/pg"), D("a/pg"), D("c/mix")])
ok(_g and "两席" in _g, "三席拒冻（深读恰好两篇，12-05 用户令「只要保留两个项目介绍」）：" + (_g or ""))
_g = _gate(10, [D("a/pg")])
ok(_g and "两席" in _g, "单席拒冻（两席=国际栏+国产栏各一篇）：" + (_g or ""))
_g = _gate(10, [D("a/pg"), D("a/pg")])
ok(_g and "缺国产栏" in _g, "两篇全国际栏拒冻（缺国产栏，D2）：" + (_g or ""))
_g = _gate(10, [D("c/mix"), D("b/tikv")])
ok(_g and "缺国际栏" in _g, "两篇全国产栏拒冻（缺国际栏，D2）：" + (_g or ""))
_g = _gate(10, [D("e/orphan"), D("a/pg")])
ok(_g and "未归属" in _g, "17 库外项目拒入两栏（D6）：" + (_g or ""))
_g = _gate(10, [D("z/none"), D("c/mix")])
ok(_g and "不在本期周数据行" in _g, "fn 不在周数据行拒冻：" + (_g or ""))
_g = _gate(10, [D("a/pg", ["x", "y", "z"]), D("c/mix")])
ok(_g and "精简拦截" in _g, "三段 body 仍被精简闸拦截（原闸门不回退）：" + (_g or ""))
_g = _gate(10, [D("A/PG"), D("c/mix")])
ok(_g is None, "fn 大小写不敏感匹配（rows 原始大小写、draft 随意）" + ("" if _g is None else "：" + _g))

# ⑥ 大盘闸红盒（P4，2026-12-04；2026-12-05 四轮：两席制底座+股票分析师口吻风格令），第 10 期起
_ok2 = [D("a/pg"), D("c/mix")]        # 两席合格深读底座（国际+国产各一，组⑥全部用例共用）
_g = _gate(10, _ok2, lens_text=None)
ok(_g and "lens 字段" in _g, "草稿缺大盘文字拒冻：" + (_g or ""))
_g = _gate(10, _ok2, lens=None)
ok(_g and "weekly_lens" in _g, "无 lens 底稿拒冻（提示先跑 weekly_lens.py）：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="本周大盘共涨 1,000 星，50 个项目有增长。")
ok(_g and "具体项目" in _g, "大盘文字零项目名拒冻：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="本周大盘共涨 1,000 星，50 个项目有增长，b/tikv 领跑。")
ok(_g and "具体项目" in _g, "仅 1 个项目名拒冻（点名合计须 ≥2）：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="本周大盘共涨 1,000 星，TiDB 生态在涨。")
ok(_g and "具体项目" in _g, "仅 1 个库名仍拒冻（库名与项目名合计 ≥2）：" + (_g or ""))
ok(_gate(10, _ok2, lens_text="你用的库这周都稳：PG、MySQL、TiDB 生态都在涨，共涨 1,000 星。") is None,
   "「你用的库」句式开场点名 17 库过闸（库名计入点名，12-04 风格令）")
ok(_gate(10, _ok2, lens_text="整体平稳：你用的库热度持平——PG、MySQL 稳，a/pg 单周 +1,000 星领跑。") is None,
   "行业分析口吻平实样稿过闸（12-05 六轮定稿：涨/持平/领跑平实词不违判断腔与槽位闸）")
ok(_gate(10, _ok2, lens_text="SQLite 与 MySQL 生态都在涨，共涨 1,000 星。") is None,
   "纯库名点名 ≥2 过闸（零项目名也算有肉）")
_g = _gate(10, _ok2, lens_text=MKT_OK + "不用担心，生态很稳。")
ok(_g and "判断腔" in _g, "判断腔词拒冻（不用担心/担心）：" + (_g or ""))
_g = _gate(10, _ok2, lens_text=MKT_OK + "AI 题材在轮动，筹码集中。")
ok(_g and "股票分析术语" in _g, "股票分析术语拒冻（题材/筹码——大盘不用股市行话，12-05 用户令）：" + (_g or ""))
_g = _gate(10, _ok2, lens_text=MKT_OK + "本周回撤集中在引擎层，板块在放量。")
ok(_g and "股票分析术语" in _g, "股票分析术语拒冻（回撤/放量——常用级股市词也禁，12-05 六轮）：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="a/pg 与 b/tikv 本周共涨 8,888 星。")
ok(_g and "槽位" in _g, "手打数字拒冻（8,888 不在底稿）：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="a/pg 与 b/tikv 上榜。" * 25)
ok(_g and "400" in _g, "大盘文字超 400 字拒冻（目标 ~300）：" + (_g or ""))
_g = _gate(10, _ok2, digest="")
ok(_g and "digest" in _g, "mp.digest 缺失拒冻：" + (_g or ""))
_g = _gate(10, _ok2, digest="字" * 121)
ok(_g and "120" in _g, "mp.digest 超 120 拒冻：" + (_g or ""))
_g = _gate(10, _ok2, lede=[["看点", "本周看点一句话"]])
ok(_g and "主编按" in _g, "草稿带 lede 拒冻（主编按已废除）：" + (_g or ""))
ok(_gate(10, [D("A/PG"), D("c/mix")],
         lens_text="本周大盘共涨 1,000 星，50 个项目有增长；A/PG 与 b/tikv 连续三周上榜。") is None,
   "大盘文字项目名大小写不敏感（A/PG 计入）")
ok(FZ.lens_norm("a\n\nb\n c\n\n\nd") == "a\n\nb\n\nc\n\nd",
   "lens_norm 任意换行折叠为空行分段（12-04 用户令「要保持分段」）")
ok(_gate(10, _ok2, lens_text="本周大盘共涨 1,000 星，TiDB 生态在涨。\n\n第二段：b/tikv 也上榜了。") is None,
   "大盘分段文字过闸（单换行也成分段，点名跨段合计，数字跨段对账）")
_g = _gate(10, _ok2, lens_text="本周大盘共涨 1,000 星，TiDB 生态在涨。\n\n第二段：b/tikv 手打 8,888 星。")
ok(_g and "8,888" in _g and "不在 lens 底稿槽位" in _g,
   "分段文字第二段的手打数字仍被槽位对账拦截：" + (_g or ""))
ok(_gate(10, _ok2, lens_text="a/pg 与 b/tikv 共涨 0.1 万星，带动监控板块到上周的 1.83 倍。") is None,
   "万位/倍率写法过槽位对账（0.1 万=1,000；1.83=tot_ratio 槽位）")
ok(_gate(9, [D("a/pg"), D("a/pg"), D("a/pg")], lens_text=None, digest="") is None,
   "第 9 期无大盘文字/digest 要求（不追溯，D1）")

# ⑦ 七轮骨架闸（2026-12-05 用户令「读者看完要知道干啥」：骨架=一句话+动手/留意/知道，事件在前）
import copy
LENS_SEC = copy.deepcopy(LENS)                     # 本周有 2 个新披露通告 + 1 个官方发版的底稿
LENS_SEC["events"] = {"sec": [{"fn": "b/tikv", "sev": "critical", "date": "2026-11-26"},
                              {"fn": "a/pg", "sev": "high", "date": "2026-11-25"}],
                      "off_missing": ["GoldenDB"], "off_by_db": {"PostgreSQL": 1}, "off_n": 2, "off_sec_n": 0,
                      "rel_off": [{"fn": "a/pg", "ver": "v1.2.37", "date": "2026-11-30"}]}
_g = _gate(10, _ok2, lens=dict(LENS, events={}))
ok(_g and "events" in _g and "weekly_lens" in _g, "底稿缺 events 事件槽拒冻（提示重跑 weekly_lens）：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="本周大盘共涨 1,000 星；SQLite 与 MySQL 生态都在涨。", lens=LENS_SEC)
ok(_g and "安全事件不可漏" in _g and "只点名 0 个" in _g,
   "有新披露通告却一个不点名 → 拒冻（安全事件不可漏闸，12-05 七轮用户令）：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="动手：b/tikv 新披露安全通告，核对补丁版本；c/mix 与 MySQL 生态都在涨，共涨 1,000 星。",
           lens=LENS_SEC)
ok(_g and "安全事件不可漏" in _g and "只点名 1 个" in _g, "只点名 1 个通告项目（须 ≥2）→ 拒冻：" + (_g or ""))
ok(_gate(10, _ok2, lens_text="动手：b/tikv、a/pg 新披露安全通告，在用的核对补丁版本；全站共涨 1,000 星。",
         lens=LENS_SEC) is None,
   "两个通告项目都点名 → 事件闸放行（行动句「谁+做什么+依据的事件」不触判断腔）")
LENS_SEC4 = copy.deepcopy(LENS_SEC)
LENS_SEC4["events"]["sec"] = [{"fn": fn} for fn in ("a/pg", "b/tikv", "c/mix", "e/orphan")]
_g = _gate(10, _ok2, lens_text="动手：a/pg、b/tikv 新披露安全通告，在用的核对补丁版本；全站共涨 1,000 星。",
           lens=LENS_SEC4)
ok(_g and "须 ≥3" in _g, "4 个通告项目时门槛升到 3（min(3, 个数)）：点名 2 个仍拒冻：" + (_g or ""))
ok(_gate(10, _ok2, lens_text="动手：a/pg、b/tikv、c/mix 新披露安全通告，在用的核对补丁版本；全站共涨 1,000 星。",
         lens=LENS_SEC4) is None, "点名 3 个 → 四通告底稿放行")
T_VER = "动手：a/pg 官方仓本周发了 v%s（%s）；b/tikv、a/pg 新披露安全通告，在用的核对补丁版本。全站共涨 1,000 星。"
ok(_gate(10, _ok2, lens_text=T_VER % ("1.2.37", "11-30"), lens=LENS_SEC) is None,
   "版本号/日期出自底稿 events（v1.2.37 / 11-30）→ 过槽位对账")
_g = _gate(10, _ok2, lens_text=T_VER % ("1.2.38", "11-30"), lens=LENS_SEC)
ok(_g and "槽位" in _g, "版本号手打漂移（v1.2.38）→ 槽位对账拦截：" + (_g or ""))
_g = _gate(10, _ok2, lens_text=T_VER % ("1.2.37", "11-31"), lens=LENS_SEC)
ok(_g and "槽位" in _g, "日期手打漂移（11-31）→ 槽位对账拦截：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="动手：a/pg 该升级了；b/tikv、a/pg 新披露安全通告。全站共涨 1,000 星。", lens=LENS_SEC)
ok(_g and "判断腔" in _g and "依据的事件" in _g, "行动句用「该升级」仍被判断腔闸拦（12-04 不替读者判断令照旧）：" + (_g or ""))
ok(_gate(10, _ok2, lens_text="一句话：这周要动手的事在周边工具。\n\n动手：b/tikv、a/pg 新披露安全通告，在用的核对补丁版本。"
         "\n\n留意：a/pg 官方仓本周发了 v1.2.37（11-30）。\n\n知道：全站共涨 1,000 星。", lens=LENS_SEC) is None,
   "七轮骨架四段样稿（一句话/动手/留意/知道）整体过闸")
ok(FZ.lens_label("动手：在用 nocodb 的，核对补丁版本。") == ("动手", "在用 nocodb 的，核对补丁版本。"),
   "lens_label 切出段标")
ok(FZ.lens_label("留意:半角冒号") == ("留意", "半角冒号"), "半角冒号也算段标")
ok(FZ.lens_label("动手能力很重要。") == (None, "动手能力很重要。"), "无冒号不算段标（不误切普通句）")
_s = FZ.market_scope(LENS_SEC)
ok(_s.startswith("核对范围：") and "GoldenDB 站里没收录官方仓" in _s and "GitHub" in _s,
   "核对范围句程序派生（GitHub 通告边界 + 未收录官方仓的库点名）")
_allsok = FZ.market_scope(LENS)
ok(_allsok == "核对范围：安全通告只核了 GitHub 上披露的，厂商自己渠道发布的公告不在内。",
   "核对范围句：各库官方仓齐全时不再加收尾（12-05 用户令：删「各库均有官方仓在册」）")
ok(FZ.market_scope({"asof": {}}) == "", "旧 lens 文件无 events → 核对范围句为空（由闸门拦）")

# ⑧ 八轮（2026-12-05 用户令「本周大盘能不能更加吸引人」）：条目段（清单）+ 定级闸 + 条目不计篇幅
ok(FZ.lens_norm("- a\n•b\n·c\n·  d") == "· a\n\n· b\n\n· c\n\n· d",
   "lens_norm 把段首 -/•/· 规范成「· 正文」（冻结件只有一种写法）")
ok(FZ.lens_norm("-5 星\n普通段 - 不是起头") == "-5 星\n\n普通段 - 不是起头",
   "负号数字、段中的「-」不误当条目（只认段首 · / • / - 空白）")
ok(FZ.lens_item("· nocodb") == "nocodb" and FZ.lens_item("·无空格") is None and FZ.lens_item("动手：x") is None,
   "lens_item 只认规范条目段「· 正文」")
_gs = FZ.lens_groups(["一句话：稳。", "动手：核对补丁版本：", "· a", "· b", "普通段"])
ok(_gs == [("一句话", "稳。", []), ("动手", "核对补丁版本：", ["a", "b"]), (None, "普通段", [])],
   "lens_groups：条目归上一个带段标的段，无段标段自成一组")
ok(_gate(10, _ok2, lens_text="动手：b/tikv、a/pg 新披露安全通告，在用的核对补丁版本：\n· b/tikv\n· a/pg"
                             "\n\n知道：全站共涨 1,000 星。", lens=LENS_SEC) is None,
   "带清单的样稿过闸（条目挂在动手段下，单换行也认）")
_g = _gate(10, _ok2, lens_text="全站共涨 1,000 星，TiDB 生态在涨。\n\n· 孤儿条目", lens=LENS_SEC)
ok(_g and "条目段" in _g, "孤儿条目（前面是无段标的普通段）拒冻：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="动手：b/tikv 新披露安全通告，在用的核对补丁版本。\n\n普通段。\n\n· 孤儿条目",
           lens=LENS_SEC)
ok(_g and "条目段" in _g, "条目前面隔了一个普通段 → 归属被打断，拒冻：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="一句话：稳。\n· 挂在一句话下", lens=LENS_SEC)
ok(_g and "条目段" in _g, "条目挂在一句话下面拒冻（一句话不挂清单）：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="动手：b/tikv 新披露严重通告，在用的核对补丁版本。", lens=LENS_SEC)
ok(_g and "定了级别" in _g, "给新通告定级（严重通告）拒冻——底稿 sev 是史上最严重级别，不是新通告的级别：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="动手：b/tikv 新披露高危/严重安全通告，在用的核对补丁版本。", lens=LENS_SEC)
ok(_g and "定了级别" in _g and "高危" in _g, "给新通告定级（高危/严重安全通告）拒冻：" + (_g or ""))
ok(_gate(10, _ok2, lens_text="动手：b/tikv、a/pg 新披露安全通告，在用的核对补丁版本。\n\n"
                             "知道：全站共涨 1,000 星，分化严重。", lens=LENS_SEC) is None,
   "「严重」不接 级/安全/通告 时是普通措辞，定级闸不误伤")
_g = _gate(10, _ok2, lens_text="动手：b/tikv、a/pg 新披露安全通告，在用的核对补丁版本：\n"
                               + "\n".join("· 第 %d 条" % i for i in range(1, 12)), lens=LENS_SEC)
ok(_g and "> 10" in _g, "清单超 10 行拒冻：" + (_g or ""))
_g = _gate(10, _ok2, lens_text="动手：b/tikv、a/pg 新披露安全通告，在用的核对补丁版本：\n· b/tikv（"
                               + "很长的简介" * 10 + "）", lens=LENS_SEC)
ok(_g and "条目「" in _g, "单条目超长拒冻：" + (_g or ""))
_fat = ("动手：b/tikv、a/pg 新披露安全通告，在用的核对补丁版本：\n"
        + "\n".join("· " + "说明文字" * 8 for _ in range(10)) + "\n\n知道：全站共涨 1,000 星。")
ok(len(FZ.lens_norm(_fat)) > 400 and _gate(10, _ok2, lens_text=_fat, lens=LENS_SEC) is None,
   "条目行不计入 400 字篇幅（正文短、清单长 → 整体 >400 仍放行）")

print("\nSIDE SELFTEST OK（%d 断言全绿）" % _n)
