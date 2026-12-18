# 给合作者的 Codex 指令

## 新批次

复制下面的指令，将 C201-C210 和分支名换成实际分配的范围。

> 在 Winky-Speed/WA2-Learning 仓库完成 C201-C210 的日语注音校对。先确认工作区干净，检查是否有同批 PR，执行 git fetch origin，从最新 origin/main 新建独立分支 proofreading/c201-c210。只处理分配的批号，勿覆盖他人工作。
>
> 阅读 proofreading 下的 AGENTS.md、README.md、PROMPT.md、GLOSSARY.md。提交前对照专名表检查读音和理由，留意被拆开的姓名。在 proofreading 目录运行 python -X utf8 jobs.py next C201-C210。每次处理返回的最多 20 条。对每条先读 prev、context、next，根据词义、句法、搭配、说话场景判断【】内全部字符的读音，再对照 old。留意语境截断、说话人变化、量词和送假名。禁止只看 queue、按词表批量填答、参考 deepseek 或其他模型的答案。无需安装游戏、依赖或编译。
>
> 只填写当次返回的 pending 行，保持 id、old、行序和五字段格式。每条都写判断和具体中文理由。keep 说明原读音适用的依据，change 说明改音依据并将正确平假名写入 new，unsure 说明尚缺的证据或分词疑点。keep 和 unsure 的 new 留空。不能确定时不要猜。
>
> 每组保存后重复 python -X utf8 jobs.py next C201-C210，直至全部完成。中断后用同一命令继续。执行 python -X utf8 jobs.py check C201-C210，确认通过后仅提交对应的 results/review-批号.jsonl。推送独立分支，向 main 提交 PR，不要合并。汇报检查结果、各判断数量、典型疑点和 PR 链接。

## 已完成首轮后的存疑项复核

以下示例适用于首轮结果已合并到 main 后。按实际分工替换批号。

> 在 Winky-Speed/WA2-Learning 仓库复核 R001、V001–V005、C001–C150、L001–L050 的存疑读音。先确认工作区干净，执行 git fetch origin，从最新 origin/main 新建独立分支 proofreading/round-01-context。阅读 proofreading/AGENTS.md、README.md、PROMPT.md、GLOSSARY.md。提交前对照专名表检查读音和理由，留意被拆开的姓名。只处理已提交结果中 decision 为 unsure 的行。
>
> 在 proofreading 目录执行 python -X utf8 jobs.py context R001 V001-V005 C001-C150 L001-L050 --unsure。可拆成较小范围执行。若缺少原结果，请报告缺失的批号，保留现有工作，不要重新初始化。只读分配批号的任务、语境与本轮结果，不看 deepseek 的答案。每条重新阅读 prev、context、next，判断【】中该次用法，保留、修改和存疑都要给出具体中文理由。只填目标字对应的假名，注意送假名和分词边界。证据充分才改为 keep 或 change。仍无法排除其他读法时保留 unsure，说明原因。
>
> 只编辑对应 results/review-批号.jsonl 的原存疑行。保持其他行、顺序、id 和 old 不变。对修改过的每批执行 python -X utf8 jobs.py check 批号。汇报复核总数、改判数量和剩余疑点。如有修改，只提交对应结果文件，推送独立分支并向 main 提交 PR。
