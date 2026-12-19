# 日语注音校对

[批次表](assignments.csv) · [判断规则与填写示例](PROMPT.md) · [专名读音表](GLOSSARY.md)

只需 Python 标准库。先确认分配给你的批号和任务类型，查批次表及现有 PR，避免重复领取。GitHub 协作从最新的 `origin/main` 新建独立分支，已有工作先保留。以下命令在 `proofreading/` 运行，示例批号请换成实际分工。Windows 可将 `python` 换成 `py -3`。

## 工作流程

1. 先读判断规则和专名表。**初审**用第一条命令，每次最多 20 条。**复核已完成批次的存疑项**用第二条，只处理获分配的 `unsure` 行。两种任务选其一。

   ```sh
   python -X utf8 jobs.py next C201-C210
   python -X utf8 jobs.py context C201-C210 --unsure
   ```

2. 逐条读 `prev`、`context`、`next`，独立判断【目标】的平假名，再对照原音。按[规则](PROMPT.md)填写判断和具体中文理由。只编辑对应的 `results/review-批号.jsonl`。初审只填本页的 `pending`，保存后重复同一条 `next` 命令即可翻页或断点续做。复核时缺少原结果就报告批号，勿重新初始化。
3. 对同一范围运行校验。只提交获分配的结果文件，向 `main` 提交 PR，说明范围、保留／改音／存疑数量、疑点与校验结果。由维护者合并。

   ```sh
   python -X utf8 jobs.py check C201-C210
   ```

没有 Python 时，按 ID 对齐同批 [queue](queue/) 与 [context](context/) 并注明未运行校验。语境文件缺失或错配时报告问题，不凭短片段猜读音。

## 给合作者的指令

把尖括号内的内容替换成实际任务后发送。

> 在 Winky-Speed/WA2-Learning 中完成〈批次范围〉的〈初审或存疑复核〉。先检查工作区及同批 PR，执行 `git fetch origin`，从最新 `origin/main` 建独立分支，勿覆盖已有工作。按 proofreading/README.md 的流程，先读 PROMPT.md 和 GLOSSARY.md，再逐条阅读前后文、判断注音并写明理由。不要参考其他答案、批量生成判断或修改游戏程序。校验通过后仅提交分配的结果文件，推送分支并向 main 提交 PR，勿自行合并。汇报各类数量、疑点、校验结果和 PR 链接。

## 维护者速查

**分配、交付和复核只更新[批次表](assignments.csv)中的对应行。** 记录负责人、初审和复核归属、实际范围、状态、日期及结果提交。细节留在 PR 和 Git 历史。流程或判断标准变化时才改相应指南。

- 「最新保留／改音／存疑」取表中状态对应的已校验版本，可能含尚未合入的本地修订。空白表示未统计或不适用。合入后更新状态及结果提交，别把同一批的多轮结果相加。
- 「复核明细数」按有记录的任务 ID 去重。风险筛查、抽查及存疑全查各有范围，只有全部任务逐条复核后才标注整批全查。游戏位置单独核验。
- C 类按词形、旧音和两侧短片段分组，L 类只按词形和旧音分组。`count` 表示覆盖位置数，一条语境只代表一处。应用改音前逐处核对相邻标注，尤其是拆开的姓名、量词和送假名。不要整组替换。
- `jobs.py status` 统计本地已创建的结果文件，包含未完成批次。`jobs.py verify` 检查任务、语境、归档及已有结果。两者都不能判断读音是否正确。
- [deepseek/](deepseek/) 保留原始初审。R 是优先疑点，V 是其他改音，K 是保留项。独立交付后，维护者可用 `python -X utf8 jobs.py compare R001` 比对 R、V、K 批次。A、B 为历史试校，使用 `check.py`。
- 需要定位原句时，先完成基线构建，在仓库根目录用虚拟环境运行 `python -X utf8 tools/catalog.py` 生成 `.local/coverage.tsv`，再用 `python -X utf8 tools/context.py all --check-only` 核对语境。定位表、完整剧本及构建产物留在本地。
