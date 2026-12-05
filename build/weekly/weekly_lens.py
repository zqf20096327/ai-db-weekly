# -*- coding: utf-8 -*-
"""weekly_lens.py — 本周大盘数字底稿（P3，2026-12-04 定案：发现雷达定位，不发预测）。

用法（dbhub_page 仓根，先跑 weekly_stats 产 week_<no>.json）:
  python -I build/weekly/weekly_lens.py --no 9

定位：给「本周大盘」板块算**全部事实数字**，编辑只写判断文字（数字走槽位，P4 对账）。
产出：_wk_hist/lens_<no>.json + stdout 摘要。只读 week_*.json，不改任何冻结档。

结构（lens_<no>.json）:
  asof     期号/快照/用到的周（snap 升序，全部 ≤ 本期）
  market   大盘读数序列：每周 {tot 总增星, ex 剔最大单仓, breadth 增星项目数, top1}
  sectors  板块指数：库(17)+类(12) × 每周 {tot, ex 剔头部, breadth 广度}；本周/前均值比值
  ai       AI 面：每周 {tot, top1_fn, ex}（top1/剔头部只在 AI 标记集内——防「剔非 AI 仓」算负数）
  nets     四张发现网：
    streak          连涨名单：近 3 周 G7>0 的项目（按类计数 + 当前周 top 成员）
    official        官方仓异动：官方仓本周增星 > 上周 且 ≥50
    newblood        新仓验真：创建 ≤45 天 → headline（官方 或 ★≥15）/ 疑似批量组（同名 token ≥3
                    个非官方低星仓）/ 其余低星噪声计数。比赛/课程作业仓不进 headline（D 裁定口径）
    surprise        预期差：板块「总额比值」与「剔头部比值」背离 ≥1.5x（表观热≠真热）
  events   事件槽（2026-12-05 七轮：用户令「读者看完要知道干啥」——骨架改「一句话+动手/留意/知道」，
           事件在前、星数在后）：sec 近 7 天新披露安全通告的项目（按星数降序；sev=项目史上最严重级别，
           **不是新通告的级别**——大盘不得据此定级，12-05 八轮定级闸）/ rel_off 官方仓
           近 7 天发版 / rel_top 全站发版按星数前 20 / stale_n 停维归档数 / off_n 官方仓数 /
           off_sec_n 官方仓里出新通告的数 / off_by_db 各库官方仓数（off_missing=站内未收录官方仓
           的库 → 冻结时程序派生「核对范围」句）。口径直接调 FZ.stats——与网页「一句话情报」同一份事实。
"""
import argparse
import glob
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))           # build/ 供 freeze_issue
import freeze_issue as FZ

HIST = r"D:\dbhub_collect\_wk_hist"
STOP_TOKENS = {"sql", "db", "dbs", "database", "postgres", "postgresql", "mysql", "sqlite",
               "engine", "server", "tool", "tools", "api", "web", "app", "cli", "gui",
               "library", "lib", "core", "lite", "plus", "the", "go", "py", "python",
               "js", "rust", "node", "java", "plugin", "sdk", "client", "studio", "cloud"}


def load_weeks(no):
    """载入 week_*.json 全部，snap 升序；本期=week_<no>.json（必须存在）。"""
    cur_path = os.path.join(HIST, "week_%03d.json" % no)
    if not os.path.exists(cur_path):
        raise SystemExit("无周数据 %s——先跑 weekly_stats.py --no %d" % (cur_path, no))
    weeks = []
    for f in sorted(glob.glob(os.path.join(HIST, "week_*.json"))):
        d = json.load(io.open(f, encoding="utf-8"))
        weeks.append(d)
    cur = json.load(io.open(cur_path, encoding="utf-8"))
    weeks.sort(key=lambda w: w["meta"]["snap"])
    return cur, [w for w in weeks if w["meta"]["snap"] <= cur["meta"]["snap"]]


def g_rows(w_rows):
    return [r for r in w_rows if (r[FZ.I["G7"]] or 0) > 0]


def market_line(rows):
    g = sorted(g_rows(rows), key=lambda r: -(r[FZ.I["G7"]] or 0))
    tot = sum(r[FZ.I["G7"]] for r in g)
    top1 = g[0] if g else None
    return {"tot": tot, "ex": tot - (top1[FZ.I["G7"]] if top1 else 0), "breadth": len(g),
            "top1": {"fn": top1[FZ.I["FN"]], "g7": top1[FZ.I["G7"]]} if top1 else None}


def sector_lines(rows, keys_of):
    agg = {}
    for r in rows:
        gv = r[FZ.I["G7"]] or 0
        if gv <= 0:
            continue
        for k in keys_of(r):
            a = agg.setdefault(k, {"tot": 0, "top1": 0, "breadth": 0})
            a["tot"] += gv
            a["top1"] = max(a["top1"], gv)
            a["breadth"] += 1
    return {k: {"tot": a["tot"], "ex": a["tot"] - a["top1"], "breadth": a["breadth"]}
            for k, a in agg.items()}


def build(no):
    cur, weeks = load_weeks(no)
    snaps = [w["meta"]["snap"] for w in weeks]
    cur_snap = cur["meta"]["snap"]

    # ---- market / sectors / ai 序列 ----
    market = [dict(snap=w["meta"]["snap"], **market_line(w["rows"])) for w in weeks]
    lib_keys = lambda r: [d for d in (r[FZ.I["DBS"]] or []) if d in FZ.INTL_DBS or d in FZ.CN_DBS]
    cat_keys = lambda r: [r[FZ.I["CAT"]]] if r[FZ.I["CAT"]] else []
    sectors = {"库": {}, "类": {}}
    for w in weeks:
        for k, v in sector_lines(w["rows"], lib_keys).items():
            sectors["库"].setdefault(k, []).append(dict(snap=w["meta"]["snap"], **v))
        for k, v in sector_lines(w["rows"], cat_keys).items():
            sectors["类"].setdefault(k, []).append(dict(snap=w["meta"]["snap"], **v))

    ai = []
    for w in weeks:
        ag = sorted([r for r in g_rows(w["rows"]) if r[FZ.I["AIK"]]], key=lambda r: -r[FZ.I["G7"]])
        tot = sum(r[FZ.I["G7"]] for r in ag)
        t1 = ag[0] if ag else None
        ai.append({"snap": w["meta"]["snap"], "tot": tot,
                   "top1": t1[FZ.I["FN"]] if t1 else None,
                   "ex": tot - (t1[FZ.I["G7"]] if t1 else 0)})

    # ---- nets[0] 连涨名单（近 3 周 G7>0；不足 3 周则取现有全部）----
    k = min(3, len(snaps))
    streak = {}
    if k >= 2:
        last = snaps[-k:]
        for w in weeks[-k:]:
            for r in g_rows(w["rows"]):
                streak.setdefault(r[FZ.I["FN"]], []).append((r[FZ.I["CAT"]], r[FZ.I["G7"]], r[FZ.I["ST"]]))
        streak = {fn: v for fn, v in streak.items() if len(v) == k and all(x[1] > 0 for x in v)}
    by_cat = {}
    for fn, v in streak.items():
        by_cat.setdefault(v[0][0], []).append(fn)
    top_streak = sorted(((fn, v[0][0], v[-1][1], v[-1][2]) for fn, v in streak.items()),
                        key=lambda x: -x[2])[:10]

    # ---- nets[1] 官方仓异动（本周 > 上周 且 ≥50）----
    official = []
    if len(snaps) >= 2:
        g_now = {r[FZ.I["FN"]]: r for r in g_rows(weeks[-1]["rows"])}
        g_prev = {r[FZ.I["FN"]]: r for r in g_rows(weeks[-2]["rows"])}
        for fn, r in g_now.items():
            if r[FZ.I["O"]] and (r[FZ.I["G7"]] or 0) >= 50:
                gp = (g_prev[fn][FZ.I["G7"]] or 0) if fn in g_prev else 0
                if (r[FZ.I["G7"]] or 0) > gp:
                    official.append({"fn": fn, "g7": r[FZ.I["G7"]], "prev": gp,
                                     "cat": r[FZ.I["CAT"]], "st": r[FZ.I["ST"]]})
        official.sort(key=lambda x: -x["g7"])

    # ---- nets[2] 新仓验真（创建 ≤45 天）----
    from datetime import date, timedelta
    cut45 = (date(int(cur_snap[:4]), int(cur_snap[4:6]), int(cur_snap[6:8])) - timedelta(days=45)).isoformat()
    news = [r for r in cur["rows"] if (r[FZ.I["CR"]] or "") >= cut45 and r[FZ.I["DB"]]]
    news.sort(key=lambda r: -r[FZ.I["ST"]])
    headline, lowstar = [], []
    for r in news:
        if r[FZ.I["O"]] or (r[FZ.I["ST"]] or 0) >= 15:
            headline.append({"fn": r[FZ.I["FN"]], "st": r[FZ.I["ST"]], "official": bool(r[FZ.I["O"]]),
                             "cat": r[FZ.I["CAT"]], "dbs": r[FZ.I["DBS"]]})
        else:
            lowstar.append(r)
    tok_groups = {}
    for r in lowstar:
        slug = r[FZ.I["FN"]].split("/")[-1].lower()
        for t in set(slug.replace("_", "-").split("-")):
            if t and t not in STOP_TOKENS:
                tok_groups.setdefault(t, []).append(r[FZ.I["FN"]])
    groups = [{"token": t, "n": len(fns), "fns": sorted(fns)}
              for t, fns in tok_groups.items() if len(fns) >= 3]
    groups.sort(key=lambda g: -g["n"])
    grouped = set(fn for g in groups for fn in g["fns"])
    # 首星广度（新建 90 天内 & 本周拿到星 & 星 <100，按类别计数——「实验仓拿第一批星」证据）
    cut90 = (date(int(cur_snap[:4]), int(cur_snap[4:6]), int(cur_snap[6:8])) - timedelta(days=90)).isoformat()
    first_star = {}
    for r in g_rows(cur["rows"]):
        if (r[FZ.I["CR"]] or "") >= cut90 and (r[FZ.I["ST"]] or 0) < 100:
            first_star.setdefault(r[FZ.I["CAT"]], []).append(r[FZ.I["FN"]])
    first_star = {c: {"n": len(fns), "top": sorted(fns)[:8]} for c, fns in sorted(
        first_star.items(), key=lambda kv: -len(kv[1]))}

    # ---- nets[3] 预期差（总额比值 vs 剔头部比值背离 ≥1.5x；需 ≥2 周史）----
    surprise = []
    if len(snaps) >= 2:
        for kind in ("库", "类"):
            for name, series in sectors[kind].items():
                if len(series) < 2 or sum(s["tot"] for s in series) < 300:
                    continue
                prev = [s for s in series[:-1]]
                avg_t = sum(s["tot"] for s in prev) / len(prev)
                avg_e = sum(s["ex"] for s in prev) / len(prev)
                if not (avg_t and avg_e):
                    continue
                rt = series[-1]["tot"] / avg_t
                re_ = series[-1]["ex"] / avg_e
                if rt and re_ and (rt / re_ >= 1.5 or re_ / rt >= 1.5):
                    surprise.append({"kind": kind, "name": name, "tot_ratio": round(rt, 2),
                                     "ex_ratio": round(re_, 2), "snap": series[-1]["snap"]})
    surprise.sort(key=lambda s: -abs(s["tot_ratio"] / max(0.01, s["ex_ratio"]) - 1))

    # ---- events 事件槽（2026-12-05 七轮：动手/留意/知道三档的事实底座——事件在前，星数在后）----
    # 口径直接调 FZ.stats：与网页「一句话情报」同一份事实（近 7 天新披露 critical/high、近 7 天发版、
    # 停维/归档），不另立算法。官方仓按库计数用「挂在哪个库就算哪个库」——O 只是布尔，没记是哪个库
    # 的官方，按首个库分组会串台（12-05 实测：按首库 4 个库显示无官方仓，按本口径只剩 GoldenDB）。
    I = FZ.I
    st = FZ.stats(cur["meta"], cur["rows"])
    off_rows = [r for r in cur["rows"] if r[I["O"]]]
    off_by_db = {db: sum(1 for r in off_rows if db in (r[I["DBS"]] or []))
                 for db in cur["meta"]["dbOrder"]}
    sec_fns = {r[I["FN"]] for r in st["sec"]}
    events = {
        "cut7": st["cut7"],
        "sec": [{"fn": r[I["FN"]], "sev": r[I["SW"]], "date": r[I["SL"]], "st": r[I["ST"]], "cat": r[I["CAT"]]}
                for r in st["sec"]],
        "rel_n": len(st["rel"]),
        "rel_off": [{"fn": r[I["FN"]], "dbs": r[I["DBS"]] or [], "ver": r[I["RV"]], "date": r[I["RP"]],
                     "st": r[I["ST"]]} for r in st["rel"] if r[I["O"]]],
        "rel_top": [{"fn": r[I["FN"]], "ver": r[I["RV"]], "date": r[I["RP"]], "st": r[I["ST"]], "cat": r[I["CAT"]]}
                    for r in sorted(st["rel"], key=lambda r: -(r[I["ST"]] or 0))[:20]],
        "stale_n": st["stale_n"],
        "stale_top": [{"fn": r[I["FN"]], "st": r[I["ST"]], "arc": bool(r[I["ARC"]]), "cat": r[I["CAT"]]}
                      for r in st["stales"][:5]],
        "off_n": len(off_rows),
        "off_sec_n": sum(1 for r in off_rows if r[I["FN"]] in sec_fns),
        "off_by_db": off_by_db,
        "off_missing": [db for db, n in off_by_db.items() if not n],
    }

    lens = {"asof": {"no": no, "snap": cur_snap, "snaps": snaps},
            "market": market, "sectors": sectors, "ai": ai, "events": events,
            "nets": {"streak": {"weeks": snaps[-k:], "n": len(streak),
                                "by_cat": {c: len(fns) for c, fns in sorted(by_cat.items(), key=lambda kv: -len(kv[1]))},
                                "top": [{"fn": fn, "cat": cat, "g7": g7, "st": st} for fn, cat, g7, st in top_streak]},
                     "official": official,
                     "newblood": {"n": len(news), "headline": headline,
                                  "batch_groups": groups, "noise_n": len(lowstar) - len(grouped),
                                  "first_star_by_cat": first_star},
                     "surprise": surprise}}
    return lens


def fmtk(n):
    n = n or 0
    return "%.0fk" % (n / 1000) if abs(n) >= 1000 else str(n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no", type=int, required=True, help="期号（week_<no>.json 须在）")
    args = ap.parse_args()
    lens = build(args.no)
    m = lens["market"][-1]
    print("== 本周大盘底稿 · 第 %d 期（快照 %s，用 %d 周：%s）" % (
        args.no, lens["asof"]["snap"], len(lens["asof"]["snaps"]), "、".join(lens["asof"]["snaps"])))
    print("  大盘: 总增星 %d | 剔最大单仓 %d | 广度 %d | top1 %s +%d" % (
        m["tot"], m["ex"], m["breadth"], (m["top1"] or {}).get("fn", "—"), (m["top1"] or {}).get("g7", 0)))
    print("  大盘序列: " + " ".join("%s:%d/%d/%d" % (x["snap"], x["tot"], x["ex"], x["breadth"]) for x in lens["market"]))
    a = lens["ai"][-1]
    print("  AI 面: 总 %d | 剔AI头部 %d（top1 %s）| 序列 %s" % (
        a["tot"], a["ex"], a["top1"] or "—",
        " ".join("%s:%d/%d" % (x["snap"], x["tot"], x["ex"]) for x in lens["ai"])))
    for kind in ("库", "类"):
        cur_snap = lens["asof"]["snap"]
        rows = [(name, s) for name, series in lens["sectors"][kind].items()
                for s in [series[-1]] if s["snap"] == cur_snap and s["tot"] >= 100]
        rows.sort(key=lambda x: -x[1]["tot"])
        print("  板块[%s]: " % kind + "、".join(
            "%s 总%d/剔%d/广%d" % (name, s["tot"], s["ex"], s["breadth"]) for name, s in rows[:10]))
    n = lens["nets"]
    print("  网1 连涨(近%d周): %d 个；类别分布 %s" % (
        len(n["streak"]["weeks"]), n["streak"]["n"],
        "、".join("%s:%d" % kv for kv in list(n["streak"]["by_cat"].items())[:8])))
    print("     top: " + "、".join("%s(+%d)" % (x["fn"], x["g7"]) for x in n["streak"]["top"][:6]))
    print("  网2 官方仓走高: " + ("、".join("%s +%d(前周+%d)" % (x["fn"], x["g7"], x["prev"]) for x in n["official"]) or "（无）"))
    nb = n["newblood"]
    print("  网3 新仓: %d 个 → headline %s | 疑似批量组 %s | 低星噪声 %d" % (
        nb["n"],
        "、".join("%s(★%s%s)" % (x["fn"], fmtk(x["st"]), "官方" if x["official"] else "") for x in nb["headline"]) or "（无）",
        "、".join("%s×%d" % (g["token"], g["n"]) for g in nb["batch_groups"]) or "（无）",
        nb["noise_n"]))
    print("     首星广度(90天内·★<100): " + "、".join(
        "%s:%d" % (c, v["n"]) for c, v in list(nb["first_star_by_cat"].items())[:6]))
    print("  网4 预期差: " + ("、".join(
        "%s·%s 总%.2fx/剔%.2fx" % (s["kind"], s["name"], s["tot_ratio"], s["ex_ratio"]) for s in n["surprise"][:6]) or "（无）"))
    ev = lens["events"]
    md_ = lambda s: (s or "")[5:]                      # 2026-11-25 → 11-25
    print("  [动手] 近 7 天新披露安全通告: %d 个项目%s" % (len(ev["sec"]),
          "（" + "、".join("%s[%s@%s]" % (x["fn"], x["sev"], md_(x["date"])) for x in ev["sec"][:6]) + "）"
          if ev["sec"] else ""))
    if ev["sec"]:
        print("          注：方括号里是项目史上最严重级别，不是这条新通告的级别——大盘只写「新披露安全通告」"
              "（定级闸拦高危/严重）")
    print("  [留意] 官方仓近 7 天发版: %d 个（全站发版 %d）%s" % (
        len(ev["rel_off"]), ev["rel_n"],
        "：" + "、".join("%s %s@%s" % (x["fn"], x["ver"], md_(x["date"])) for x in ev["rel_off"][:6])
        if ev["rel_off"] else ""))
    print("  官方仓 %d 个，其中出新通告 %d 个 | 站内未收录官方仓的库: %s" % (
        ev["off_n"], ev["off_sec_n"], "、".join(ev["off_missing"]) or "无"))
    print("  [知道] 停维/归档（工具类口径）: %d 个%s" % (ev["stale_n"],
          "；top " + "、".join("%s(★%s%s)" % (x["fn"], fmtk(x["st"]), "，已归档" if x["arc"] else "")
                               for x in ev["stale_top"]) if ev["stale_top"] else ""))
    out = os.path.join(HIST, "lens_%03d.json" % args.no)
    json.dump(lens, io.open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("LENS DONE ->", out)


if __name__ == "__main__":
    main()
