# 周刊出刊 SOP（第 9 期起正式链路）

> 2026-11-29 用户裁定：选 **B** —— 周刊数据生产走本 SOP 的官方喂料器，
> `build/build.py` 全站重建链路在 G2 切换后与卡片宇宙脱钩的问题**另行处理**，
> 不阻塞出刊。本文件是周刊链路的唯一权威操作文档。

## 决策记录

- **为什么旧链路死了**：第 5 期以前，`build.py`（sources→taxonomy→classify→
  interp→assemble→emit）产出全量数据行，`freeze_issue.py` 直接消费。
  2026-11-08 G2 切换（解读层四层存储）+ 11-16 卡片宇宙（11,993 张档案卡、
  `gen_cards` 双出口 JSON）后，build.py 的旧数据形态不再生产，但
  `freeze_issue.py`（10 月起的正式件）与 `data/weekly.js` 冻结机制一直没变。
- **第 5~8 期的临时旁路**：`build/_wk_stats.py` + `build/_wk_freeze.py`
  （硬编码 5~8 期参数）+ `_wk_hist/` 惰性历史拉取，产出与旧 assemble 行结构
  完全一致的 32 列行，喂给 freeze_issue 出刊。上线验证：新旧脚本同跑
  第 8 期逐字节一致（除分钟级 `built` 时间戳）；回放第 8 期与已冻结记录
  13 字段中 11 字段精确复现，唯二差异（AI 数 885→888、MCP 527→531）为
  11-28 冻结后 CI 判定层日更带来的**输入漂移**，非代码差异。
- **2026-11-29 转正**：旁路参数化改名入库为 `build/weekly/` 三件套，
  临时脚本删除。`build.py` 与本链路的关系：build.py 修活后可回来做全站口径，
  但**周刊出刊永远不依赖它**。

## 链路总览

```
collect 仓每晚采集（git 历史 = 快照档案）
        │
        ├─ weekly_hist.py    保险丝：从 git 历史把某日快照落盘 _wk_hist/
        │                    （常规出刊不用跑：当期=数据现房，基准=上期留存）
        ▼
   weekly_stats.py     按周重建 32 列行 → _wk_hist/week_NNN.json + 选题摘要
        │                （人工闸门在这里：照摘要挑深读）
        ▼
   weekly/issues/issue-NNN.json  ← 人写：导读/深读三篇/一句话情报候选
        ▼
   weekly_freeze.py     草稿+周数据 → 冻结进 data/weekly.js（FZ.check 门禁）
        ▼
   部署（既有 gh-pages 通道）→ 出刊后检查
```

## 固定口径

- **宇宙基线**：11,993 张站内档案卡（用户裁定 11-22）。`weekly_stats.py`
  开跑时卡片数不符会打印警告——站点重部署过就要知情确认，必要时更新脚本 TOTAL。
- **D / B 快照**：D = 发刊当日（UTC 采集日，锚点=当日最后一次「采集」提交）；
  B = 上期 D（+7 天回退）。增星 = D 星数 − B 星数，B 缺档的新仓计 None（45% 覆盖为正常）。
- **轮值班表**（第 5~8 期惯例外推）：**奇数期板块席 = intl、偶数期 = cn**；
  类别席按 `监控 → 建模/设计 → 测试/质量 → 高可用` 四期一轮（第 9 期 = intl / 监控）。
  `--side` / `--wheel` 可手工覆盖。
- **出刊日** = 上期 +7 天（历史惯例周二，非周一）。`weekly_freeze.py` 自动推，
  与上期星期错位会警告。
- **静态身份取当前口径**：卡片宇宙/归属/判定层用**跑 stats 当天**的状态
  （judge 按 sha 键控，历史不可变；istate 指向最新 sha）。这带来已知漂移：
  回放旧期时 AI 类计数可能比当年冻结值略高——属输入漂移，不是 bug。

## Runbook（出刊日，照单执行）

1. **确认数据就绪**：collect 仓当日晨班「采集」已 push（北京时间下午起稳妥，
   UTC 当日 05:22 左右出锚点）。`git -C D:/dbhub_collect log --format='%h %ad %s'
   --date=iso -3 -- data/live/pool.ndjson` 看到当日采集即就绪。
2. **跑数据 + 选题摘要**：
   `python -I build/weekly/weekly_stats.py --no 9 --snap 20261201`
   （base 自动 = 上期 20261124，缺档会提示一键补拉。）
   产出 `_wk_hist/week_009.json` + 摘要（增星/发版/安全/停维/新项目/两席候选）。
   顶部警告（宇宙漂移）有输出必须先分诊再继续。
3. **人工闸门 —— 挑深读**：照摘要选 3 篇（优先：数据异动 > 生态缺口 >
   重大发版；AI 保底=连续 4 期窗口内须有 1 篇 AI×数据库；90 天冷却不重题）。
   写 `weekly/issues/issue-00N.json`（照上一期格式）。
4. **冻结**：`python -I build/weekly/weekly_freeze.py 9`
   **check 全绿才继续**；warns 逐条分诊：冷却违规→换稿；AI 保底→补深读；
   sanity（收录数漂移 >5%）→ 核对快照锚点。
5. **部署**：既有 gh-pages 构建部署通道（本步只改 `data/weekly.js`，走正常重建）。
6. **出刊后检查**：`/weekly/9/` 可访问、`archive.html` 列出新期、
   sitemap 含 `/weekly/9/`。

## 断档恢复 / 审计复现

- 上期基准或当期快照缺档：`python -I build/weekly/weekly_hist.py --snap YYYYMMDD`
  （锚点=当日最后一次采集提交；blobless 仓 git 拉取不通时自动回退
  **gh api raw 8 并发**——Clash 死时 git 全挂、gh 实测稳，11-29 验证
  git/gh 双通道产物与 API 原件逐字节一致）。
- **`--force` 前先备份**：`--force` 会原地覆盖（旧版曾把首分片截断成 0 字节）。
- 补历史期（如第 1~4 期重建）：hist 拉 D 与 B → stats → 拿旧草稿 freeze。
  注意第 1~4 期的旧行结构差异（growth 双格式兼容期）。

## `_wk_hist/` 治理（本地缓存，不入库）

- `.gitignore` 已加 `_wk_hist/`（collect 仓）。当前存量 ~202MB（5 期 pool + 4 期 enrich）。
- 保留策略：**上期 base 必留**（出刊刚需）；更老的 enrich_<snap>（~40MB/期）
  可定期清，重拉只需一条 hist 命令；`week_NNN.json`（~4MB/期）是数据档案建议留。
- MSYS 坑：`/tmp` 与 `$TEMP` 是同一目录（cygpath 实证），对拍备份别放这两处之一
  再用另一个路径写——11-29 曾因此自我覆盖对拍基线。

## 已知事故档案

- **11-29 对拍基线自我覆盖**：重放覆盖目标后，把「重放产物」当「原件备份」
  再比一次（假等价）。教训：对拍基线先 `cp` 到带时间戳的独立文件名，
  比对脚本只读不写。
- **11-29 `--force` 截断事故**：旧版 dump_enrich 先 `open("wb")` 截断再拉取，
  网络失败把 `00.json` 留成 0 字节。已修：先取全量字节再落盘，回退通道整批重写。
- **判定层日更漂移**：回放第 8 期 AI 数 885→888——CI 每晚新增 judge 条目所致，
  输入漂移非代码差异；若对拍旧期以「冻结记录」为基准而非重算值。
