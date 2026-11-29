# -*- coding: utf-8 -*-
"""weekly_hist.py — 周刊数据源 as-of 落盘（正式化，原 _wk_hist 惰性拉取的脚本化）。

把 collect 仓指定采集日的数据从 git 历史落盘到 _wk_hist/，供 weekly_stats 回放：
  pool_<D>.ndjson        该日候选池全量
  enrich_<D>/             该日 enrich 分片（rel_ver/sec_n/commit_7d 等 as-of 值）

取数锚点 = 该日（UTC）最后一次「采集」提交 —— pool.ndjson 与 enrich 分片同笔
提交（collected），单锚即可拿到当日一致的池+富集，无需两笔对齐。

常规出刊不需要本脚本：D=昨夜快照 data/live/ 即现货、B=上期快照已在 _wk_hist。
它服务于三种场景：上期基准缺失（本地被清）、补历史期、审计复现。

用法（dbhub_page 仓根）:
  python -I build/weekly/weekly_hist.py --snap 20261124
  python -I build/weekly/weekly_hist.py --snap 20261124 --force   # 已存在也重拉
"""
import argparse
import io
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

COLLECT = r"D:\dbhub_collect"
GH_REPO = "repos/zqf20096327/dbhub_collect"
HIST = os.path.join(COLLECT, "_wk_hist")


def git_bytes(args, cwd):
    r = subprocess.run(["git"] + args, capture_output=True, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError("git %s 失败: %s" % (args[:3], r.stderr.decode("utf-8", "replace")[:200]))
    return r.stdout


def gh_blob(sha):
    """gh api raw 拉单 blob（Clash 死时 git 惰性拉取挂，此通道实测稳）。"""
    r = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github.raw",
                        "%s/git/blobs/%s" % (GH_REPO, sha)], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("gh blob %s 失败: %s" % (sha[:12], r.stderr.decode("utf-8", "replace")[:150]))
    return r.stdout


def find_anchor(snap):
    """该日（UTC）最后一次含 data/live/pool.ndjson 变更的提交 → sha。"""
    day = "%s-%s-%s" % (snap[:4], snap[4:6], snap[6:8])
    out = git_bytes(["log", "--format=%H", "--since=%sT00:00:00Z" % day,
                     "--until=%sT23:59:59Z" % day, "--", "data/live/pool.ndjson"],
                    COLLECT).decode("utf-8")
    shas = [l.strip() for l in out.splitlines() if l.strip()]
    if not shas:
        raise SystemExit("快照 %s（%s）当日无采集提交，池与基准都不存在——该日期不可用" % (snap, day))
    return shas[0]  # git log 倒序，首行即当日最后一笔


def dump_pool(anchor, snap):
    dst = os.path.join(HIST, "pool_%s.ndjson" % snap)
    try:
        blob = git_bytes(["show", anchor + ":data/live/pool.ndjson"], COLLECT)
        ch = "git"
    except RuntimeError:
        print("[回退] git 拉取不通，pool 改走 gh api raw")
        sha = git_bytes(["ls-tree", "--format=%(objectname)", anchor,
                         "data/live/pool.ndjson"], COLLECT).decode("utf-8").strip().split()[-1]
        blob = gh_blob(sha)
        ch = "gh api"
    n = sum(1 for x in blob.split(b"\n") if x.strip())
    with io.open(dst, "wb") as f:
        f.write(blob)
    print("pool_%s.ndjson 写入 %d 行（%s，%s）" % (snap, n, anchor[:9], ch))
    return dst


def dump_enrich(anchor, snap):
    dstdir = os.path.join(HIST, "enrich_%s" % snap, "state", "enrich_cache_shards")
    os.makedirs(dstdir, exist_ok=True)
    tree = git_bytes(["ls-tree", "-r", "--format=%(objectname) %(path)", anchor,
                      "state/enrich_cache_shards/"], COLLECT).decode("utf-8")
    entries = [l.split(" ", 1) for l in tree.splitlines() if l.strip()]
    if not entries:
        raise SystemExit("锚点 %s 无 enrich 分片，快照 %s 不可回放" % (anchor[:9], snap))

    def write_one(pair):
        sha, path = pair
        dst = os.path.join(HIST, "enrich_%s" % snap, path)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with io.open(dst, "wb") as f:
            f.write(git_bytes(["cat-file", "blob", sha], COLLECT))

    try:
        write_one(entries[0])                            # 探路：git 通道可用性
        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(write_one, entries[1:]))
        ch = "git×%d" % len(entries)
    except RuntimeError:
        print("[回退] git 惰性拉取不通，整批改走 gh api raw（8 并发）")
        with ThreadPoolExecutor(max_workers=8) as ex:
            blobs = list(ex.map(lambda p: gh_blob(p[0]), entries))
        for (sha, path), blob in zip(entries, blobs):
            dst = os.path.join(HIST, "enrich_%s" % snap, path)
            with io.open(dst, "wb") as f:
                f.write(blob)
        ch = "gh api×%d" % len(entries)
    print("enrich_%s/state/enrich_cache_shards/ 落盘 %d 分片（%s）" % (snap, len(entries), ch))
    return dstdir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snap", required=True, help="快照日 YYYYMMDD（UTC 采集日）")
    ap.add_argument("--force", action="store_true", help="已存在也重拉")
    args = ap.parse_args()
    if len(args.snap) != 8 or not args.snap.isdigit():
        raise SystemExit("--snap 须为 YYYYMMDD")
    os.makedirs(HIST, exist_ok=True)
    have_pool = os.path.exists(os.path.join(HIST, "pool_%s.ndjson" % args.snap))
    have_enr = os.path.isdir(os.path.join(HIST, "enrich_%s" % args.snap))
    if have_pool and have_enr and not args.force:
        print("快照 %s 已落盘（--force 重拉）" % args.snap)
        return
    anchor = find_anchor(args.snap)
    print("锚点提交:", anchor)
    if not have_pool or args.force:
        dump_pool(anchor, args.snap)
    if not have_enr or args.force:
        dump_enrich(anchor, args.snap)
    print("HIST DONE")


if __name__ == "__main__":
    main()
