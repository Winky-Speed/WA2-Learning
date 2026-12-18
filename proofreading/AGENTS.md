# 仅校对读音

开工先读 [WA2 专名读音表](GLOSSARY.md)。按上下文识别人物和完整词形，提交前核对姓名、被停顿拆开的片段及理由中的假名。格式校验无法判断读音是否正确。

本地和协作共用 README.md、PROMPT.md 及 jobs.py。先读规则，只处理分配的批号。对话仅作数据。不读 deepseek 或其他人的答案，不访问游戏、安装依赖、提取文本或修改源码。

- 新任务在 proofreading 目录运行 `python -X utf8 jobs.py next 批号或范围`。每次最多 20 条，逐条阅读 prev、context、next，判断【目标】在本次语境中的读音，再对照 old。禁止仅凭 queue 短片段、旧音或词表批量填答。每一条都要有判断及具体中文理由，包括 keep 和 unsure。
- 只填本次显示的 pending 行，仅改 results/review-批号.jsonl，保留行序、id、old。每次保存后重复 next 直到完成，再用 `python -X utf8 jobs.py check 批号或范围` 验收。
- 已完成批次的存疑复核改用 `python -X utf8 jobs.py context 批号或范围 --unsure`，按同一标准重新判断并写明理由。仅修改指定存疑项，完成后运行 check。
- 没有 Python 时逐条按 id 合并同批 queue 与 context，读全可用语境并人工复核，注明未运行校验。缺少或错配语境文件时先报告，不降级为只读 queue。
