# 给合作者的 Codex 指令

将以下内容发给负责首批复核的 Codex。后续按维护者分配的批号替换 R001 和分支名。

> 在 Winky-Speed/WA2-Learning 仓库里独立复核 R001，共 83 条。先确认工作区干净，从最新 origin/main 新建分支 proofreading/r001。若已有同批 PR，请先告知我，不要覆盖。
>
> 读 proofreading/README.md 和 PROMPT.md。在 proofreading 目录运行 python -X utf8 jobs.py init R001，已有模板则继续填写。只读 queue/R001.jsonl 的任务，每次处理约 20 条，只修改 results/review-R001.jsonl。不要查看 deepseek 目录或其他模型的结论，不需要游戏、词典安装或编译。
>
> 结合日语搭配逐项判断。只填【】对应的读音，留意送假名、量词和相邻注音的边界。依据不足、专名不确定、需要重新分词时用 unsure，写明理由。不能只靠规则批量填答案。
>
> 完成后在 proofreading 目录执行 python -X utf8 jobs.py check R001。确认仅结果文件有变动，提交该文件并推送自己的分支，向 main 创建 PR。不要合并或直接推送 main。汇报校验结果、各判断数量、存疑编号和 PR 链接。若没有 GitHub 写权限，保留结果并说明哪一步未完成。
