# 日语字幕校对

**无需安装游戏或任何第三方依赖。** A、B 两批试校均已收录。请按维护者分配的批号工作。所有 queue 批次均可查阅[前后文](context/)。可直接复制[给 Codex 的指令](HANDOFF.md)。任务可能涉及剧透。请在私有仓库内协作。

| 批号 | 任务数 | 对应注音位置 | 用途 |
| --- | ---: | ---: | --- |
| R001 | 83 | 83 | 存疑、读音冲突、疑似分词或假名边界问题 |
| V001–V005 | 472 | 472 | 其他 DeepSeek 修改建议的独立复核 |
| C001–C931 | 93,094 | 124,734 | 多读法、数字等依相邻字符分组 |
| L001–L122 | 12,157 | 177,835 | 其余按词形与当前读音归类，先审高频词 |
| K001–K100 | 9,945 | 9,945 | DeepSeek 其他保留项，按需抽查 |
| 合计 | 115,751 | 313,069 | 1,159 批，每批最多 100 项 |

第一阶段数据库包含 76,534 条双语记录、313,336 处学习注音。另有 48 处已试校、219 处标注与原作保护范围重叠。续页重复显示的位置也计入位置数。C、L 涵盖之前没审过的 302,569 处。未匹配日文的汉化额外内容不在范围内。

## 领取与交付

和维护者约定批号并检查有无同名 PR，一批一分支。先从最新 origin/main 新建分支，例如 proofreading/r001。以下命令在 proofreading 目录执行，Windows 也可以用 py -3 代替 python。

~~~shell
python -X utf8 jobs.py status
python -X utf8 jobs.py init R001
~~~

1. 按 [校对规则](PROMPT.md) 阅读分配的 queue/批号.jsonl，需要时查同批 context/批号.jsonl，填写 results/review-批号.jsonl。建议每次 20 条。init 遇到已有文件会停止，直接续填即可。没有 Python 时也可按样例手工创建结果。
2. 任务的 old 是游戏基线注音。独立判断，不读其他模型答案。context 只截取目标附近的片段，彼此不连续，不能根据前后编号推测剧情。count 是该组覆盖的位置数。C 按目标、旧音及两边各至多两个字符分组，L 仅按词形和旧音分组。所示语境只代表一个例子，不能保证组内处处相同。不同读法均可能成立时标 unsure，注明需要哪类上下文。多处共享一组不会触发自动替换。
3. 完成后运行下方校验。只提交自己的结果文件，创建面向 main 的 PR。写明批号、保留/修改/存疑数量及需要进一步核实的编号。

~~~shell
python -X utf8 jobs.py check R001
~~~

## 查前后文和复核存疑项

按 id 查同名批次的 [context](context/) 文件。prev 为同章上一页末尾，context 为【目标】左右各最多 18 字，next 为下一页开头。相邻页各截取最多 18 字，截断处添加省略号。续页合并后再找相邻页，缺失的一侧留空。脚本顺序在剧情分支处可能与实际播放顺序不同。每个分组只展示原任务的代表例。

以下命令均只读。第一条查一个编号。第二条只列出指定范围内当前标记为 unsure 的记录，需要本地已有这些批次的完整结果。请按实际分工替换批号。

~~~shell
python -X utf8 jobs.py context C201 --id C-3de79c71f2a25f64
python -X utf8 jobs.py context R001 V001-V005 C001-C005 --unsure
~~~

分批复核时可将范围缩小至单批。每行输出包含批号、任务 ID、词形、旧音、覆盖数和语境。不要把这些字段复制进结果文件。对已有结果无需再运行 init。只修改获分配的存疑行，依据仍不足时保留 unsure。逐批运行 jobs.py check 批号。

## 维护者使用

- [初审记录与复核说明](deepseek/README.md) 供复核后对照。用 `python -X utf8 jobs.py compare R001` 查看与 DeepSeek 的分歧，仅适用于 R/V/K。
- `python -X utf8 jobs.py verify` 验证清单、任务与语境哈希、编号、覆盖数量、初审结果及已有提交。校验通过只表明数据结构完整。status 在本地统计结果文件，无法看到其他人尚未合并的分支。
- 生成定位表后，在仓库根目录运行 `python -X utf8 tools/context.py all --check-only` 核对基线。用 `python -X utf8 tools/context.py C201` 在 .local/context 生成单批样例。维护者可用 `python -X utf8 tools/context.py all --export-review` 重新生成全部短语境与校验清单。
- 试校 A/B 的 tasks、results、check.py 继续保留，用 `python -X utf8 check.py` 检查。新批次改用 jobs.py。
- 同版游戏完成第一阶段基线构建后，在仓库根目录用 `.\.venv\Scripts\python.exe -X utf8 tools\catalog.py` 复现清单并在本地生成 .local/coverage.tsv。脚本要求基线与当前清单一致。通过编号回查整组原句后，维护者单独修正规则、验证和构建。不要提交定位表、完整剧本或游戏成品。
