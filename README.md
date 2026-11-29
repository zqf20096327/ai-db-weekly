# AI DB Weekly · 数据库开源生态周刊

> **数据库开源生态的一周动态，5 分钟看完。**
> 安全通告、版本发布、增星黑马、新项目 —— 每一条都有数据出处。
> 36,000+ 仓库每晚自动采集，每周一刊。

**在线阅读：<https://zqf20096327.github.io/ai-db-weekly/>**

[![License: MIT](https://img.shields.io/badge/License-MIT-informational.svg)](LICENSE)
![纯静态](https://img.shields.io/badge/纯静态-正文零_JS-blue)
![last commit](https://img.shields.io/github/last-commit/zqf20096327/ai-db-weekly)

*Data-driven, fully automated weekly observatory of the open-source database ecosystem — 17 ecosystems, 36,000+ repositories, refreshed nightly.*

适合和数据库打交道的人：**DBA、后端工程师、数据库选型者、国产数据库生态关注者**。

![周刊首页](docs/shots/weekly-1129.png)

## 解决什么问题

数据库开源圈的信息是碎的：

- **要盯的事太多**：安全通告（GHSA / CVE）、发版、停维预警、生态新工具，散落在 GitHub、邮件列表和群聊里；
- **Trending 只看 3 天**：看不出一周的真实变化，TiDB / OceanBase / 达梦这类国产生态基本不在它的视野里；
- **选型缺并排数据**：找一个 PostgreSQL 备份工具，得在十几个仓库间来回翻 README。

本站把这三件事交给一条全自动数据管道：**每晚扫描 36,000+ 仓库，周刊只报这一周真正变化的事件**；查状态、做选型，交给站内工具页 —— 编辑层制造访问理由，数据层承接访问意图。

## 页面速览

**项目浏览** —— 约 12,000 张项目卡，按数据库、类别、属性、语言筛选，卡片、清单两种视图。

![项目浏览](docs/shots/projects-1129.png)

**项目对比** —— 挑 2-4 个同类项目，12 个维度的信号并排，选型不靠印象。

![项目对比](docs/shots/compare-1129.png)

**生态页** —— 每个数据库一张生态页：本体、周边工具、覆盖格局，缺口一眼可见。

![PostgreSQL 生态页](docs/shots/db-postgresql-1129.png)

**往期周刊** —— 每期独立成页、全部归档，随时回看。

![往期周刊](docs/shots/archive-1129.png)

## 规模与数据来源

**17 个数据库生态**（PostgreSQL、MySQL、TiDB、OceanBase、达梦 …）· **36,000+ 仓库**每晚采集 · **约 12,000 张项目卡** · **约 12,800 个静态页**全部收录 sitemap · **数据日更，周刊每周一发布**

```mermaid
flowchart LR
    A[GitHub 公开仓库] --> B[每晚自动采集<br/>dbhub_collect]
    B --> C[信号富集 +<br/>AI 结构化解读]
    C --> D[纯静态站点<br/>GitHub Pages]
    D --> E[周刊 · 每周一刊<br/>工具页 · 日更]
```

- 采集管道开源在姊妹仓库 [dbhub_collect](https://github.com/zqf20096327/dbhub_collect)：每晚由 GitHub Actions 自动执行，本仓库只负责构建与呈现；
- AI 解读只在**构建期离线**运行、产物固化，页面无任何运行时 AI 调用；
- 正文页面零 JavaScript；工具页（浏览 / 对比）脚本为渐进增强，禁用脚本也能看。

## 为什么可以信它

口径公开，宁可显示「—」也不编数字：

- 类别归属是**规则推导**：每张项目卡带置信度与依据串，不冒充人工判断；
- 维护状态两档：**已归档** = GitHub 官方 Archived；**疑似停维** = 星标 ≥100 且 7 天零提交（首页预警卡口径更严：≥1k、仅工具类）；
- 周增星只对有历史基线的项目显示，新入库项目如实标「—」；
- 活跃度指数公式公开：`近7天提交×2 + 近30天发版×15 + 贡献者档(≤20)`，封顶 100；
- 「x / 12 类工具覆盖」：12 个工具类别中有收录的类别数，空缺即选型信号。

## 反馈与支持

- **纠错 / 建议 / 催更**：分类不对、归属有误、想要的功能 —— 直接[提 Issue](https://github.com/zqf20096327/ai-db-weekly/issues/new)，每条都会看；
- 觉得有用的话点个 **Star** —— 这是对这条每晚自动采集管道最好的鼓励。

## 路线图

- [x] 周刊稳定连载（创刊于 2026 年 10 月，每周一发布）
- [x] 约 12,000 张项目卡 · 17 个生态页 · 自选对比 · 全量 sitemap
- [ ] 每期同步发布 GitHub Issue（Watch 仓库即可订阅）
- [ ] RSS / 公众号分发
- [ ] 深读文章 AI 初稿管线（生成 + 人工把关）
- [ ] 未归类项目的认领机制

## 许可

代码与构建脚本以 [MIT](LICENSE) 许可发布；站点数据（项目指标、归属与解读）采集自 GitHub 公开仓库，权利归原项目作者，引用请注明来源。

---

<details>
<summary><strong>维护者文档</strong> —— 本地预览 · 设计规范 · 数据重建 · 部署</summary>

### 本地预览

站内链接使用 `/ai-db-weekly/` 前缀的绝对路径，本地预览需挂在同子路径下：

```bash
python -m http.server 8124 --directory <含 ai-db-weekly/ 站点目录的父目录>
# 访问 http://localhost:8124/ai-db-weekly/
```

### 设计规范（维护约束）

- **字体三角色制**：拉丁与数字使用自托管 **Inter**（`assets/fonts/InterVariable.woff2`，OFL 许可，woff2 可变字重 352KB），中文回退系统栈（PingFang / 微软雅黑）；等宽 `--mono` **只用于字面量**——项目名（`.repo`）、版本号、GHSA / CVE、`<code>`。数字对齐靠全局 `tabular-nums`，不要给纯数字加 `.mono`。
- **字重只许 4 档**：400 / 600 / 700 / 800。
- **色彩语义**：红=风险、蓝=品牌/版本、绿=增长、青=新项目、琥珀=国产板块/中危。速览四卡左边条按此映射。
- **导读为固定模板**：亮点 / 风险 / 规模三行结构，数字与项目名自动注入，每行 ≤45 字避免折行。
- **首页纵向顺序**：期号 → 标题 → 副标语 → 本期数字 → 导读 → 一句话情报 → 深读 → 速览 → 工具行。

### 交互约定

- 筛选状态实时写入地址栏 hash（`#db=…&cat=…&sort=…`），可分享可收藏；
- 跨页跳转带预筛选参数（首页卡片 / 速览卡 / 深读卡 → 项目浏览器）；
- 行内徽章：`已归档` / `疑似停维` / `新`。

### 周刊生产

深读选稿由数据信号驱动（增星异动、生态缺口、重大发版），「为什么是它」用数字回答；正文人工把关后上刊。

### 数据重建

```bash
python build/build.py --collect-dir D:/dbhub_collect --out . --report
```

构建为模块化流水线（`build/` 下一个模块一个脚本）：`sources` → `taxonomy`（17 库口径）→ `classify`（规则分类）+ `interp`（AI 解读护栏）→ `assemble`（归属并集）→ `emit`（输出）→ `report`（报告）。数据源：`data/live/pool*.ndjson`、`state/` 下 256 分片缓存（解读 / 富集 / 证据）、`config/overrides.json`（人工认领）与 git 历史池快照差分（周增星）。

### 部署（GitHub Pages）

- `main` 分支 = 源码与构建脚本；`gh-pages` 分支 = 纯静态构建产物；
- 站点部署在子路径 `/ai-db-weekly/`，站内链接使用该前缀的绝对路径；`.nojekyll` 已就位；
- 正文页零 JS；`/projects/`、`/compare/` 的脚本为渐进增强，产物带指纹缓存。

</details>
