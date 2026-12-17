# 给合作者的 Codex 指令

## 已完成首轮后的存疑项复核

以下示例适用于首轮结果已合并到 main 后。按实际分工替换批号。

> 在 Winky-Speed/WA2-Learning 仓库复核 R001、V001–V005、C001–C150、L001–L050 的存疑读音。先确认工作区干净，执行 git fetch origin，从最新 origin/main 新建独立分支 proofreading/round-01-context。阅读 proofreading/AGENTS.md、README.md、PROMPT.md。只处理已提交结果中 decision 为 unsure 的行。
>
> 在 proofreading 目录执行 python -X utf8 jobs.py context R001 V001-V005 C001-C150 L001-L050 --unsure。可拆成较小范围执行。若缺少原结果，请报告缺失的批号，保留现有工作，不要重新初始化。只读分配批号的任务、语境与本轮结果，不看 deepseek 的答案。根据 prev、context、next 判断【】中该次用法。只填目标字对应的假名，注意送假名和分词边界。证据充分才改为 keep 或 change。仍无法排除其他读法时保留 unsure，说明原因。
>
> 只编辑对应 results/review-批号.jsonl 的原存疑行。保持其他行、顺序、id 和 old 不变。对修改过的每批执行 python -X utf8 jobs.py check 批号。汇报复核总数、改判数量和剩余疑点。如有修改，只提交对应结果文件，推送独立分支并向 main 提交 PR。

## 新批次示例

按维护者分配的批号替换 R001 和分支名。

> 在 Winky-Speed/WA2-Learning 仓库里独立复核 R001，共 83 条。先确认工作区干净，从最新 origin/main 新建分支 proofreading/r001。若已有同批 PR，请先告知我，不要覆盖。
>
> 读 proofreading/README.md 和 PROMPT.md。在 proofreading 目录运行 python -X utf8 jobs.py init R001，已有模板则继续填写。读取 queue/R001.jsonl 的任务，有歧义时按 id 查 context/R001.jsonl，每次处理约 20 条，只修改 results/review-R001.jsonl。不要查看 deepseek 目录或其他模型的结论，不需要游戏、词典安装或编译。
>
> 结合日语搭配逐项判断。只填【】对应的读音，留意送假名、量词和相邻注音的边界。依据不足、专名不确定、需要重新分词时用 unsure，写明理由。不能只靠规则批量填答案。
>
> 完成后在 proofreading 目录执行 python -X utf8 jobs.py check R001。确认仅结果文件有变动，提交该文件并推送自己的分支，向 main 创建 PR。不要合并或直接推送 main。汇报校验结果、各判断数量、存疑编号和 PR 链接。若没有 GitHub 写权限，保留结果并说明哪一步未完成。
