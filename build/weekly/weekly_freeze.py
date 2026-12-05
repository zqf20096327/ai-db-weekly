# -*- coding: utf-8 -*-
"""weekly_freeze.py — 把某期草稿按该周数据冻结进 data/weekly.js（正式件，包装 freeze_issue）。

先决条件（按序，见 docs/周刊SOP.md）：
  1. weekly_stats.py 已产 _wk_hist/week_<no>.json
  2. weekly/issues/issue-<no>.json 草稿已写好（深读=人工选题）
  3. 第 10 期起：weekly_lens.py 已产 _wk_hist/lens_<no>.json（大盘数字走槽位对账）

用法（dbhub_page 仓根）:
  python -I build/weekly/weekly_freeze.py 9
  python -I build/weekly/weekly_freeze.py 9 --pub 2026-12-01   # 出刊日非默认周一时显式给
"""
import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))           # build/ 供 freeze_issue
import freeze_issue as FZ

HIST = r"D:\dbhub_collect\_wk_hist"


def pub_date_of(no):
    """出刊日=上期 +7 天（历史惯例为周二，非周一）；推不出（首期/断档）则要 --pub。"""
    weekly = FZ.load_weekly()
    prevs = [r["date"] for n, r in weekly.items() if n < no and r.get("date")]
    if not prevs:
        return None
    import datetime as dt
    last = max(dt.date.fromisoformat(d) for d in prevs)
    pub = last + dt.timedelta(days=7)
    if pub.weekday() != last.weekday():
        print("[警告] 出刊日星期与上期错位（上期 %s 星期%s → 推得 %s），人工核对" % (last, last.isoweekday(), pub))
    return pub.isoformat()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("no", type=int, help="期号")
    ap.add_argument("--pub", help="出刊日 YYYY-MM-DD（默认=上期+7 天）")
    args = ap.parse_args()

    stats_path = os.path.join(HIST, "week_%03d.json" % args.no)
    if not os.path.exists(stats_path):
        raise SystemExit("无周数据 %s——先跑 weekly_stats.py --no %d" % (stats_path, args.no))
    draft_path = os.path.join(HERE, "..", "..", "weekly", "issues", "issue-%03d.json" % args.no)
    draft_path = os.path.normpath(draft_path)
    if not os.path.exists(draft_path):
        raise SystemExit("无草稿 %s——先人工选题写 issue-%03d.json（第 10 期起深读两篇=国际栏+国产栏各一，"
                         "1-9 期三篇）" % (draft_path, args.no))

    pub = args.pub or pub_date_of(args.no)
    if not pub:
        raise SystemExit("推不出出刊日（上期不在 data/weekly.js？）——用 --pub YYYY-MM-DD 显式给")

    cache = json.load(io.open(stats_path, encoding="utf-8"))
    meta, rows = cache["meta"], cache["rows"]
    draft = json.load(io.open(draft_path, encoding="utf-8"))
    assert draft.get("no", args.no) == args.no, "草稿期号不符"

    lens = None
    lens_path = os.path.join(HIST, "lens_%03d.json" % args.no)
    if args.no >= 10 and not os.path.exists(lens_path):
        raise SystemExit("缺大盘底稿 %s——先跑 weekly_lens.py --no %d（SOP Runbook 2.5），"
                         "第 10 期起大盘数字走槽位对账" % (lens_path, args.no))
    if os.path.exists(lens_path):
        lens = json.load(io.open(lens_path, encoding="utf-8"))

    FZ.slim_gate(args.no, draft, rows, lens)   # 精简+两栏+大盘闸：两段制/流程话/两栏配额/主编按废除/大盘三道文字闸+槽位对账
    rec = FZ.build_record(args.no, pub, draft, meta, rows, FZ.stats(meta, rows), lens)
    FZ.save_weekly(args.no, rec)
    print("OK 第 %d 期已冻结（%s · 快照 %s，深读 %d 篇，收录 %s）"
          % (args.no, pub, rec["snap"], len(rec["deep"]), format(rec["total"], ",")))
    warns = FZ.check(args.no, rec, FZ.load_weekly())
    if not warns:
        print("  check: 全绿")
    for w in warns:
        print("  [warn]", w)
    if warns:
        print("  （warns 逐条分诊：冷却违规=换稿；AI 保底=补 AI 深读；sanity=核对快照锚点）")
    print("FREEZE DONE")


if __name__ == "__main__":
    main()
