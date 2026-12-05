# -*- coding: utf-8 -*-
"""weekly_stats.py — 按周重建卡片宇宙数据行（freeze_issue.stats 的直接输入，正式件）。

数据源（全部本地）：
  站内卡片   <OneDrive>/site/data/all-*.json（11,993 现役档案=本周宇宙）
  现池/国产段 D:/dbhub_collect/data/live/pool*.ndjson（license/section 等静态身份）
  判定层     state/interp_state.json + state/interp/judge/shards（ai_kind/eco/persona）
  周历史     _wk_hist/pool_<snap>.ndjson（发刊周池；缺档先跑 weekly_hist.py）
             _wk_hist/enrich_<snap>/state/enrich_cache_shards（发版/安全/提交 as-of）

行结构 32 列逐列镜像 build/assemble.py；g7 口径镜像（新仓 None）。
产出：_wk_hist/week_<no>.json {meta, rows} + 选题摘要（stdout）。

口径（2026-11-29 用户裁定，选 B）：
  - TOTAL=11,993 档案宇宙基线，卡片数漂移 → 警告不中止（站点重部署需知情）
  - base 快照缺档不自动拉历史（常规出刊 base=上期，档就在 _wk_hist）

用法（dbhub_page 仓根）:
  python -I build/weekly/weekly_stats.py --no 9 --snap 20261201 --base 20261124
  python -I build/weekly/weekly_stats.py --no 8 --snap 20261124   # 回放（base 自动）
"""
import argparse
import datetime as dt
import glob
import io
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))           # build/ 供 freeze_issue
import freeze_issue as FZ

COLLECT = r"D:\dbhub_collect"
HIST = os.path.join(COLLECT, "_wk_hist")
SITE = r"C:\Users\qifang.zhou\OneDrive\桌面\tmp\dbhub_collect\项目卡片\site\data"

TOTAL = 11993                                          # 站内档案宇宙基线（用户裁定）
# 轮值班表（第 5~8 期惯例外推）：奇数期=intl、偶数期=cn；类别席 4 期一轮
# 5 intl/监控 · 6 cn/建模设计 · 7 intl/测试质量 · 8 cn/高可用 · 9 intl/监控 · …
WHEELS = ["监控", "建模/设计", "测试/质量", "高可用"]
DB_ORDER = ["PostgreSQL", "MySQL", "Oracle", "SQLite", "SQL Server", "ClickHouse",
            "MariaDB", "TiDB", "OceanBase", "PolarDB", "Dameng", "openGauss",
            "GaussDB", "GBase", "TDSQL", "YashanDB", "GoldenDB"]
CAT_ORDER = ["内核/引擎", "安全/审计", "测试/质量", "备份", "监控", "高可用", "迁移",
             "建模/设计", "连接/代理", "开发库", "管理", "平台", "应用", "其他"]


def load_jsons(pattern):
    out = {}
    for f in sorted(glob.glob(pattern)):
        for k, v in json.load(io.open(f, encoding="utf-8")).items():
            out[k.lower()] = v          # 分片键=GitHub 原始大小写，统一小写
    return out


def load_ndjson(path):
    m = {}
    with io.open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            it = json.loads(ln)
            m[it["full_name"].lower()] = it
    return m


def fmtk(n):
    n = n or 0
    return "%.0fk" % (n / 1000) if abs(n) >= 1000 else str(n)


def resolve_base(no, snap):
    """base=上期基准快照（发刊周-7 天），缺档给一键提示不自动拉。"""
    d = dt.date(int(snap[:4]), int(snap[4:6]), int(snap[6:8]))
    b = (d - dt.timedelta(days=7)).strftime("%Y%m%d")
    have = os.path.exists(os.path.join(HIST, "pool_%s.ndjson" % b))
    if not have:
        print("[提示] 基准快照 pool_%s.ndjson 缺档：python -I build/weekly/weekly_hist.py --snap %s" % (b, b))
    return b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no", type=int, required=True, help="期号")
    ap.add_argument("--snap", required=True, help="发刊周快照日 YYYYMMDD（UTC 采集日）")
    ap.add_argument("--base", help="增星基准快照日（默认=上期=发刊周-7天）")
    ap.add_argument("--side", choices=["intl", "cn"], help="板块主打（默认按期号轮转）")
    ap.add_argument("--wheel", help="类别席（默认按期号轮转）")
    args = ap.parse_args()

    base = args.base or resolve_base(args.no, args.snap)
    pool_d_path = os.path.join(HIST, "pool_%s.ndjson" % args.snap)
    if not os.path.exists(pool_d_path):
        raise SystemExit("发刊周快照缺档：python -I build/weekly/weekly_hist.py --snap %s" % args.snap)
    side, wheel = args.side, args.wheel
    if not (side and wheel):
        # 按第 5~8 期惯例外推：奇数期=intl、偶数期=cn；类别席 (no-5)%4 轮转
        s = "intl" if args.no % 2 == 1 else "cn"
        w = WHEELS[(args.no - 5) % len(WHEELS)]
        side, wheel = side or s, wheel or w

    # ---- 静态身份（当前快照口径：档案宇宙/归属/判定层） ----
    cards = {}
    for f in glob.glob(os.path.join(SITE, "all-*.json")):
        for it in json.load(io.open(f, encoding="utf-8"))["items"]:
            cards[it["fn"]] = it            # 卡片 fn 已全小写
    if len(cards) != TOTAL:
        print("[警告] 档案宇宙 %d 张 ≠ 基线 %d——站点重部署过？确认后更新本文件 TOTAL" % (len(cards), TOTAL))

    cur_pool = load_ndjson(os.path.join(COLLECT, "data", "live", "pool.ndjson"))
    cn_set = set(load_ndjson(os.path.join(COLLECT, "data", "live", "pool_cn.ndjson")))
    _istate = json.load(io.open(os.path.join(COLLECT, "state", "interp_state.json"),
                                encoding="utf-8")).get("items") or {}
    istate = {k.lower(): v for k, v in _istate.items()}     # 账本键大小写混合
    judge = load_jsons(os.path.join(COLLECT, "state", "interp", "judge", "shards", "*.json"))

    def judge_of(fn):                                     # fn 已是小写
        sha = (istate.get(fn) or {}).get("sha") or ""
        return (judge.get(sha) or {}).get("classification") or {}

    # ---- 按周重建 ----
    I = FZ.I
    pool_d = load_ndjson(pool_d_path)
    pool_b = load_ndjson(os.path.join(HIST, "pool_%s.ndjson" % base)) \
        if os.path.exists(os.path.join(HIST, "pool_%s.ndjson" % base)) else {}
    enr = load_jsons(os.path.join(HIST, "enrich_%s" % args.snap,
                                  "state", "enrich_cache_shards", "*.json"))
    rows, miss = [], 0
    for fn, c in cards.items():
        it = pool_d.get(fn)
        if it is None:
            miss += 1
            continue                       # 发刊周还不在池/不在站：不进该周统计
        orig_fn = it.get("full_name") or fn                # 行内展示用 GitHub 原始大小写
        st = it.get("stars") or 0
        old = pool_b.get(fn)
        g7 = (st - old["stars"]) if old else None
        e = enr.get(fn) or {}
        cl = judge_of(fn)
        aik = cl.get("ai_kind") or ""
        aik = "" if aik == "other" else aik
        rows.append([
            orig_fn, (it.get("description") or "")[:80], it.get("language") or "", st,
            it.get("forks") or 0, (c["dbs"] or [""])[0], c["dbs"], c["cat"], 2,
            aik, c.get("off") or 0, "cn" if fn in cn_set else "i",
            it.get("created_at") or "", (it.get("pushed_at") or "")[:10],
            e.get("commit_7d"), e.get("commit_90d"), e.get("rel_ver") or "",
            e.get("rel_days"), e.get("sec_n") or 0, e.get("sec_worst"),
            e.get("contrib_n"), g7, "", it.get("license") or "",
            it.get("homepage") or "", 1 if it.get("archived") else 0,
            e.get("sec_last") or "", (e.get("rel_pub") or "")[:10],
            "active", cl.get("eco") or "", cl.get("persona") or "", "site"])
    meta = {"built": time.strftime("%Y-%m-%d %H:%M"), "snap": args.snap, "growthBase": base,
            "total": TOTAL, "g7cov": sum(1 for r in rows if r[I["G7"]] is not None),
            "attributed": len(rows), "enriched": len(enr), "dbOrder": DB_ORDER,
            "catOrder": CAT_ORDER}
    out = os.path.join(HIST, "week_%03d.json" % args.no)
    json.dump({"meta": meta, "rows": rows},
              io.open(out, "w", encoding="utf-8"), ensure_ascii=False)
    st_ = FZ.stats(meta, rows)
    print("")
    print("== 第 %d 期 · 快照 %s（基准 %s）· 档案在池 %d（缺 %d）· 产 %s"
          % (args.no, args.snap, base, len(rows), miss, os.path.basename(out)))
    print("  AI %d（MCP %d）| 新披露 %d | 发版 %d | 停维/归档 %d | 新项目 %d"
          % (st_["ai_n"], st_["ai_mcp"], len(st_["sec"]), len(st_["rel"]), st_["stale_n"], len(st_["news"])))
    print("  增星全站: " + "、".join("%s +%d(★%s)" % (r[I["FN"]], r[I["G7"]], fmtk(r[I["ST"]])) for r in st_["topg"][:8]))
    print("  增星国产: " + ("、".join("%s +%d" % (r[I["FN"]], r[I["G7"]]) for r in st_["topg_cn"][:6]) or "（空）"))
    print("  发版: " + ("、".join("%s %s@%s%s" % (r[I["FN"]], str(r[I["RV"]])[:14], r[I["RP"]], "(官方)" if r[I["O"]] else "") for r in st_["rel"][:8]) or "（空）"))
    print("  安全: " + ("、".join("%s[%s@%s]" % (r[I["FN"]], r[I["SW"]], r[I["SL"]]) for r in st_["sec"][:5]) or "（空）"))
    print("  停维: " + ("、".join("%s(★%s,%s)" % (r[I["FN"]], fmtk(r[I["ST"]]), "归档" if r[I["ARC"]] else "C90=0") for r in st_["stales"][:5]) or "（空）"))
    print("  新项目: " + ("、".join("%s(★%s,%s,%s)" % (r[I["FN"]], fmtk(r[I["ST"]]), r[I["CAT"]], r[I["CR"]]) for r in st_["news"][:6]) or "（空）"))
    side_dbs = set(DB_ORDER[:FZ.CN_AT]) if side == "intl" else set(DB_ORDER[FZ.CN_AT:])
    cand = sorted([r for r in rows if r[I["CAT"]] == wheel and r[I["DB"]]],
                  key=lambda r: (-(r[I["G7"]] or 0), -r[I["ST"]]))[:6]
    scand = sorted([r for r in rows if set(r[I["DBS"]] or []) & side_dbs],
                   key=lambda r: (-(r[I["G7"]] or 0), -r[I["ST"]]))[:6]
    print("  类别席[%s]候选: " % wheel + ("、".join("%s(★%s,+%s,C7=%s)" % (r[I["FN"]], fmtk(r[I["ST"]]), r[I["G7"]] or 0, r[I["C7"]]) for r in cand) or "（空）"))
    print("  板块席[%s]候选: " % side + ("、".join("%s(★%s,+%s,%s)" % (r[I["FN"]], fmtk(r[I["ST"]]), r[I["G7"]] or 0, r[I["CAT"]]) for r in scand) or "（空）"))
    # 两栏候选（2026-12-04 两栏制：每期国际/国产两栏深读都不能空，D2 裁定；未归属不进两栏，D6 裁定）
    intl_cand = sorted([r for r in rows if FZ.side_kind(r[I["DBS"]]) == "国际"],
                       key=lambda r: (-(r[I["G7"]] or 0), -r[I["ST"]]))[:6]
    cn_cand = sorted([r for r in rows if FZ.side_kind(r[I["DBS"]]) == "国产"],
                     key=lambda r: (-(r[I["G7"]] or 0), -r[I["ST"]]))[:6]
    print("  国际栏候选: " + ("、".join(
        "%s(★%s,+%s,%s)" % (r[I["FN"]], fmtk(r[I["ST"]]), r[I["G7"]] or 0, r[I["CAT"]])
        for r in intl_cand) or "（空）"))
    print("  国产栏候选: " + ("、".join(
        "%s(★%s,+%s,%s,%s[%s])" % (r[I["FN"]], fmtk(r[I["ST"]]), r[I["G7"]] or 0, r[I["CAT"]],
                                   FZ.side_sub(r[I["DBS"]]),
                                   "/".join(sorted(set(r[I["DBS"]] or []) & set(FZ.CN_DBS))))
        for r in cn_cand) or "（空）"))
    print("")
    print("STATS DONE")


if __name__ == "__main__":
    main()
