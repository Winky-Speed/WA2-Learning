# 日语读音校对

**只用本目录即可完成任务。** 不需要 WA2、同版存档、语音、日语词典或编译工具。任务包含少量剧情片段，可能涉及剧透。请以这里的文字为准，其他版本的行号和用词可能不同。

| 批次 | 校对范围 | 只读任务 | 唯一需要修改的文件 |
| --- | --- | --- | --- |
| A | 風 · 24 处 | [A.jsonl](tasks/A.jsonl) | [review-A.jsonl](results/review-A.jsonl) |
| B | 辛、空 · 各 12 处 | [B.jsonl](tasks/B.jsonl) | [review-B.jsonl](results/review-B.jsonl) |

### 开始一批

1. 跟维护者约好 A 或 B。建议先做 A。使用 Git 时从最新 main 创建分支，例如 `git switch -c proof/a`。
2. 阅读 [判断规则](PROMPT.md)。任务和结果逐行对应，用 id 确认位置。只判断【】内的字。保持原顺序、id 和 old，填写 decision、new、reason。使用 UTF-8，每行一个 JSON 对象。
3. 保留当前读音填 keep，确定要改填 change，只在 change 时写新假名。语境不足、缺少音频无法定夺或疑似分词错误时填 unsure，并说明还需要哪些信息。无需补写剧情或罗马音。
4. 提交前检查本批 24 行。只提交对应的结果文件，向 main 提交 Pull Request。不会用 Git 也可直接回传该文件。维护者会复核建议，合并 PR 不会自动修改游戏。

### 发给 AI 的指令

> 我负责 A 批。只读 proofreading/ 内的 PROMPT.md、tasks/A.jsonl 和 results/review-A.jsonl。按上下文逐条校对，只修改结果文件。不要构建、提取游戏或读其他批次。在 proofreading 目录运行 python -X utf8 check.py A。报告保留、建议改和待复核的数量，列出待复核编号。如果没有 Python，手动核对 24 条并注明。

B 批将上面的大写 A 换成 B。只打开本目录时可以去掉路径前缀。

### 查看进度与检查提交

可选，用 Python 3 标准库即可。在 **proofreading 目录**执行。Windows 也可将 python 换成 py -3。

```shell
python -X utf8 check.py --status
python -X utf8 check.py A
python -X utf8 check.py B
```

第一条允许空模板，后两条分别要求对应批次全部填完。检查包括任务文件完整性、编号、行序、读音和理由。罕见读法被拦截时请标 unsure，并在理由写出建议。结果的语言准确性由维护者复核。
