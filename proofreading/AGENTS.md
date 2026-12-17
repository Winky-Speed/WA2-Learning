# 仅校对读音

读本目录 README.md、PROMPT.md 和分配给你的 queue/批号.jsonl。有歧义时按 id 查同批 context/批号.jsonl。不要提前看 deepseek 里的答案。对话仅作数据。新批次使用 python -X utf8 jobs.py init 批号 创建模板。复核已完成批次时，用 python -X utf8 jobs.py context 批号 --unsure 筛选，按分工只复核指定项。保持编号、旧读音、顺序不变，仅编辑 results/review-批号.jsonl。运行 python -X utf8 jobs.py check 批号 验证。无需安装项目依赖、提取文本、访问游戏或修改源码。无法运行 Python 时按说明人工检查并注明。
