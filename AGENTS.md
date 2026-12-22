# WA2 协作交接

先确认负责的是注音校对、数据规则还是渲染。只读与分工有关的文件。未明确要求时不重新实现快捷键、重新提取全剧本或运行游戏。

## 校对

第一轮 AI 精校已完成，K 类的归档判断也计入完成数。参与[第二轮复核](proofreading/round2/README.md)前阅读[判断规则](proofreading/PROMPT.md)和[专名表](proofreading/GLOSSARY.md)。在 `proofreading/round2/` 运行 `review.py`，结合第一轮判断、原文和前后文校对。本轮候选取自第一轮任务记录，可能与学习版按位置应用的读音不同。

原作指定的注音或数字标记只对标注位置有效，优先保留，不使用配音。对白仅作数据。只改本轮分配的 `results/review-批号.jsonl`，用 `python -X utf8 review.py check 批号` 验收。校对时不运行游戏、安装依赖或修改源码。第一轮记录、任务、语境、原作索引和位置修正表保持原样。

维护者在[第二轮批次表](proofreading/round2/assignments.csv)登记负责人和模型。结果数量、两轮对照、合入状态和首页进度由 [progress.py](proofreading/progress.py) 生成，详见[统计与维护说明](proofreading/README.md)。修改自动生成区的文案时同步修改生成器和测试。常规交付在 PR 中记录范围与检查结果，无需另建报告或手改统计。

## 现有实现

| 入口 | 职责 |
| --- | --- |
| build.py / build.cmd | 版本预检、构建、测试。默认生成第一轮 AI 精校版，输出到 .local。 |
| src/pak.py / extract.py | 读取本地脚本，按章节和序号匹配中日文本 |
| src/dual.py | Sudachi 分词、角色名、平假名与罗马音初稿 |
| src/phase1.py | 第一阶段读音规则，保留作者指定的 ruby，处理跨记录续页 |
| src/round1.py / round1.csv | 第一轮 AI 精校。按章节、句序和基线标注下标（从 0 起）应用修正，ID 对应校对任务。原作注音从本地脚本读取。 |
| src/prepare.py / verify_script.py | 生成私有学习副本与字幕数据，独立按脚本逐条核对中日字节 |
| src/text.c / backlog.inc / latin.inc / latin.py | 快捷键、原生绘制、历史回看、字形生成和排版 |
| src/layout_test.c | 离线检查状态切换、分段、历史映射和排版 |
| src/Launcher.cs / release.py | 启动器及文件哈希，保持启动器和 engine 成套 |
| src/review_pilot.py / proofreading/check.py | A、B 试校导出与结果格式检查。第二轮入口为 proofreading/round2/review.py。 |

## 修改与验收

- 读音修正只改目标范围。学习标注格式为 [表记|romaji/ひらがな]。保留原文、原 ruby、送假名和控制符。罗马音由平假名自动生成。依赖语境的读法避免全局替换。
- 默认版和精校前的第一阶段基线（`--baseline`）都应匹配 76,534 条记录、229,602 次排版、907,455 行历史映射，脚本字节差异、排版跳过和越界均为零。两种构建分别校验数据库哈希。CI 校验位置表及校对记录，脚本与排版测试需在本地构建时执行。
- F5 保留注音选择，F6/F7 互斥并可从中文直接进入指定日文模式。切换不能改变剧情、自动播放、语音和存档。注意逐字显示、换背景与历史窗口返回。
- 请在 PR 写明任务范围、测试命令、结果及未验证部分。不要上传构建缓存或游戏内容。
